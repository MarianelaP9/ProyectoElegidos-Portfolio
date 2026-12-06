from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from django.db import OperationalError, connection, connections
from django.db.models.signals import post_save
from django.test import Client, TestCase, TransactionTestCase, override_settings

from .models import Cuenta, Evento, HabilitacionVotoEvento, PerfilAcademico, Proyecto, Voto
from .tests_votacion import AJUSTES, DatosVotacion


@override_settings(**AJUSTES)
class PruebasAPIVotacion(DatosVotacion, TestCase):
    @property
    def url_participacion(self):
        return f"/api/events/{self.evento.pk}/participation/"

    @property
    def url_habilitacion(self):
        return f"/api/events/{self.evento.pk}/eligibility/"

    def test_admin_valida_con_un_checkbox_y_permite_votar_sin_otras_altas(self):
        from django.urls import reverse
        from django.utils import timezone
        from .models import AuditoriaCuenta
        self.perfil.delete()
        HabilitacionVotoEvento.objects.all().delete()
        Cuenta.objects.filter(pk=self.cuenta.pk).update(validado=False)
        admin = Cuenta.objects.create_superuser("validador@example.invalid", nombre_visible="Validador")
        self.client.force_login(admin)
        ruta = reverse("admin:core_cuenta_change", args=[self.cuenta.pk])
        self.assertContains(self.client.get(ruta), 'name="validado"')
        fecha = timezone.localtime(self.cuenta.fecha_registro)
        datos = {"correo": self.cuenta.correo, "nombre_visible": "Validada", "rol": "student", "validado": "on", "fecha_registro_0": fecha.strftime("%Y-%m-%d"), "fecha_registro_1": fecha.strftime("%H:%M:%S")}
        self.assertEqual(self.client.post(ruta, datos).status_code, 302)
        self.cuenta.refresh_from_db()
        self.assertTrue(self.cuenta.validado)
        self.assertTrue(AuditoriaCuenta.objects.filter(cuenta=self.cuenta, detalle__validado=True).exists())
        self.client.force_login(self.cuenta)
        self.assertTrue(self.client.get(self.url_habilitacion).json()["can_vote"])
        self.assertEqual(self.votar().status_code, 201)
        self.error(self.votar(clave=uuid4()), 409, "ALREADY_VOTED")
        self.client.force_login(admin)
        datos.pop("validado")
        self.assertEqual(self.client.post(ruta, datos).status_code, 302)
        self.cuenta.refresh_from_db()
        self.assertFalse(self.cuenta.validado)
        self.assertEqual(Voto.objects.count(), 1)

    def test_staff_sin_permiso_no_puede_validar_cuentas(self):
        from django.urls import reverse
        Cuenta.objects.filter(pk=self.cuenta.pk).update(validado=False)
        staff = Cuenta.objects.create_user("staff-no-validador@example.invalid", is_staff=True)
        self.client.force_login(staff)
        respuesta = self.client.post(reverse("admin:core_cuenta_change", args=[self.cuenta.pk]), {"validado": "on"})
        self.assertEqual(respuesta.status_code, 403)
        self.cuenta.refresh_from_db()
        self.assertFalse(self.cuenta.validado)

    def test_consulta_sin_voto_coincide_exactamente_con_contrato_y_no_escribe(self):
        esperado = {"event_id": str(self.evento.pk), "participation_status": "not_voted", "has_voted": False, "vote": None}
        for _ in range(2):
            respuesta = self.client.get(self.url_participacion)
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(respuesta.json(), esperado)
            self.assertEqual(respuesta["Cache-Control"], "no-store")
            self.assertEqual(respuesta["Pragma"], "no-cache")
        self.assertFalse(Voto.objects.exists())

    def test_respuesta_perdida_se_recupera_por_get_y_reintento_sin_duplicar(self):
        # Simula que la respuesta del POST no llega al consumidor.
        self.votar()
        respuesta = self.client.get(self.url_participacion)
        self.assertEqual(respuesta.status_code, 200)
        estado = respuesta.json()
        self.assertEqual(estado, {"event_id": str(self.evento.pk), "participation_status": "voted", "has_voted": True, "vote": estado["vote"]})
        self.assertEqual(set(estado["vote"]), {"event_id", "vote_id", "vote_status", "registered_at"})
        replay = self.votar()
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(estado["vote"], replay.json())
        self.assertEqual(Voto.objects.count(), 1)

    def test_identidad_en_cuerpo_o_query_no_permite_votar_por_otra_cuenta(self):
        otra = Cuenta.objects.create_user("ajena@example.invalid", nombre_visible="Nombre privado")
        for campo in ("user_id", "cuenta_id", "account_id", "vote_id"):
            self.error(self.votar(**{campo: str(otra.pk)}), 400, "INVALID_REQUEST")
        for campo in ("user_id", "cuenta_id", "account_id"):
            respuesta = self.client.post(f"{self.url}?{campo}={otra.pk}", {"project_id": str(self.proyecto.pk)}, content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(self.clave))
            self.error(respuesta, 400, "INVALID_REQUEST")
        self.assertFalse(Voto.objects.exists())
        # Un encabezado inventado tampoco sustituye la sesión.
        respuesta = self.client.post(self.url, {"project_id": str(self.proyecto.pk)}, content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(self.clave), HTTP_X_USER_ID=str(otra.pk))
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(Voto.objects.get().cuenta_id, self.cuenta.pk)

    def test_consultas_rechazan_identidad_cuerpo_y_parametros_extra(self):
        self.votar()
        for url in (self.url_participacion, self.url_habilitacion):
            for query in (f"?user_id={self.cuenta.pk}", f"?user_id={uuid4()}", "?account_id=ajeno", "?page=1", "?user_id=a&user_id=b"):
                self.error(self.client.get(url + query), 400, "INVALID_REQUEST")
            self.error(self.client.generic("GET", url, '{"user_id":"ajeno"}', content_type="application/json"), 400, "INVALID_REQUEST")

    def test_aislamiento_entre_cuentas_incluso_staff(self):
        recibo_ajeno = self.votar().json()
        otra = Cuenta.objects.create_user("sin-voto@example.invalid", is_staff=True, is_superuser=True)
        self.client.force_login(otra)
        estado = self.client.get(self.url_participacion).json()
        self.assertEqual(estado["participation_status"], "not_voted")
        self.assertFalse(estado["has_voted"])
        self.assertIsNone(estado["vote"])
        self.assertNotIn(recibo_ajeno["vote_id"], str(estado))
        habilitacion = self.client.get(self.url_habilitacion).json()
        self.assertEqual(habilitacion["participation_status"], "not_voted")
        self.assertFalse(habilitacion["is_enabled"])
        self.error(self.client.get(self.url_participacion + f"?user_id={self.cuenta.pk}"), 400, "INVALID_REQUEST")
        self.error(self.votar(clave=uuid4()), 403, "NOT_ENABLED")

    def test_recibo_no_revela_datos_personales_eleccion_ni_clave(self):
        self.votar()
        respuesta = self.client.get(self.url_participacion)
        for secreto in (self.cuenta.correo, str(self.cuenta.pk), str(self.proyecto.pk), str(self.clave)):
            self.assertNotIn(secreto, respuesta.content.decode())
        self.assertEqual(respuesta["Cache-Control"], "no-store")

    def test_consultas_sin_sesion_expirada_o_cuenta_inactiva(self):
        for url in (self.url_participacion, self.url_habilitacion):
            self.error(Client().get(url), 401, "AUTH_REQUIRED")
        sesion = self.client.session
        sesion.set_expiry(self.ahora - timedelta(seconds=1))
        sesion.save()
        self.error(self.client.get(self.url_participacion), 401, "AUTH_REQUIRED")
        self.client.force_login(self.cuenta)
        Cuenta.objects.filter(pk=self.cuenta.pk).update(is_active=False)
        for url in (self.url_participacion, self.url_habilitacion):
            self.error(self.client.get(url), 401, "AUTH_REQUIRED")

    def test_eventos_inexistentes_ocultos_y_borradores_comparten_error_json(self):
        for sufijo in ("participation", "eligibility"):
            inexistente = self.client.get(f"/api/events/{uuid4()}/{sufijo}/")
            self.error(inexistente, 404, "NOT_FOUND")
            for estado in ("hidden", "draft"):
                Evento.objects.filter(pk=self.evento.pk).update(estado_publicacion=estado)
                respuesta = self.client.get(f"/api/events/{self.evento.pk}/{sufijo}/")
                self.assertEqual(respuesta.status_code, 404)
                self.assertEqual(respuesta.json(), inexistente.json())

    def test_consultar_voto_no_exige_habilitacion_perfil_proyecto_visible_o_evento_abierto(self):
        recibo = self.votar().json()
        Cuenta.objects.filter(pk=self.cuenta.pk).update(validado=False)
        PerfilAcademico.objects.filter(pk=self.perfil.pk).delete()
        Proyecto.objects.filter(pk=self.proyecto.pk).update(estado_publicacion="hidden", es_elegible=False)
        Evento.objects.filter(pk=self.evento.pk).update(votacion_cierra=self.ahora)
        estado = self.client.get(self.url_participacion)
        self.assertEqual(estado.status_code, 200)
        self.assertEqual(estado.json()["vote"], recibo)
        habilitacion = self.client.get(self.url_habilitacion).json()
        self.assertEqual(set(habilitacion["reason_codes"]), {"ALREADY_VOTED", "NOT_ENABLED", "EVENT_CLOSED"})
        self.assertFalse(habilitacion["can_vote"])
        self.error(self.votar(clave=uuid4()), 409, "ALREADY_VOTED")

    def test_identificadores_de_evento_invalidos_devuelven_json_uniforme(self):
        for identificador in ("no-es-uuid", "null", "123"):
            for sufijo in ("eligibility", "participation"):
                self.error(self.client.get(f"/api/events/{identificador}/{sufijo}/"), 404, "NOT_FOUND")
            respuesta = self.client.post(f"/api/events/{identificador}/votes/", {"project_id": str(self.proyecto.pk)}, content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(self.clave))
            self.error(respuesta, 404, "NOT_FOUND")

    def test_contrato_de_habilitacion_y_estado_de_evento(self):
        esperado = {"event_id": str(self.evento.pk), "is_enabled": True, "requires_academic_profile": False, "profile_status": "not_required", "participation_status": "not_voted", "can_vote": True, "reason_codes": []}
        self.assertEqual(self.client.get(self.url_habilitacion).json(), esperado)
        Evento.objects.filter(pk=self.evento.pk).update(votacion_abre=self.ahora + timedelta(minutes=10))
        estado = self.client.get(self.url_habilitacion).json()
        self.assertEqual(estado["reason_codes"], ["EVENT_CLOSED"])
        self.assertFalse(estado["can_vote"])
        self.error(self.votar(), 409, "EVENT_CLOSED")
        Evento.objects.filter(pk=self.evento.pk).update(votacion_abre=self.evento.votacion_abre, votacion_cierra=self.ahora)
        self.assertEqual(self.client.get(self.url_habilitacion).json()["reason_codes"], ["EVENT_CLOSED"])

    def test_perfil_incompleto_y_externo_coinciden_entre_habilitacion_y_confirmacion(self):
        PerfilAcademico.objects.filter(pk=self.perfil.pk).update(ramo=None)
        estado = self.client.get(self.url_habilitacion).json()
        self.assertFalse(estado["requires_academic_profile"])
        self.assertEqual(estado["profile_status"], "not_required")
        self.assertTrue(estado["can_vote"])
        Cuenta.objects.filter(pk=self.cuenta.pk).update(rol="client")
        estado = self.client.get(self.url_habilitacion).json()
        self.assertFalse(estado["requires_academic_profile"])
        self.assertEqual(estado["profile_status"], "not_required")
        self.assertTrue(estado["can_vote"])
        self.assertEqual(self.votar().status_code, 201)

    def test_participacion_esta_limitada_al_evento_actual(self):
        self.votar()
        otro = Evento.objects.create(periodo_academico=self.periodo, titulo="Otro", estado_publicacion="published", votacion_abre=self.evento.votacion_abre, votacion_cierra=self.evento.votacion_cierra)
        estado = self.client.get(f"/api/events/{otro.pk}/participation/").json()
        self.assertFalse(estado["has_voted"])
        self.assertIsNone(estado["vote"])

    def test_lecturas_rechazan_escrituras_y_post_requiere_csrf(self):
        for url in (self.url_participacion, self.url_habilitacion):
            for metodo in (self.client.post, self.client.put, self.client.patch, self.client.delete):
                respuesta = metodo(url, {}, content_type="application/json")
                self.error(respuesta, 405, "METHOD_NOT_ALLOWED")
                self.assertEqual(respuesta["Allow"], "GET")
        seguro = Client(enforce_csrf_checks=True)
        seguro.force_login(self.cuenta)
        self.assertEqual(seguro.get(self.url_participacion).status_code, 200)
        self.error(self.votar(cliente=seguro), 403, "CSRF_FAILED")

    def test_fallos_de_confirmacion_tienen_error_uniforme_sin_detalles_privados(self):
        for fallo, estado, codigo in ((OperationalError("SQL y correo privado"), 503, "SERVICE_UNAVAILABLE"), (RuntimeError("secreto interno"), 500, "INTERNAL_ERROR")):
            with patch("core.vistas_votacion.registrar_voto", side_effect=fallo):
                respuesta = self.votar()
            self.error(respuesta, estado, codigo)
            self.assertEqual(set(respuesta.json()["error"]), {"code", "message"})
            self.assertNotIn(str(fallo), respuesta.content.decode())
            self.assertEqual(respuesta["Cache-Control"], "no-store")
        self.assertFalse(Voto.objects.exists())
        self.assertEqual(self.client.get(self.url_participacion).json()["participation_status"], "not_voted")

    def test_fallo_de_consulta_no_se_interpreta_como_sin_voto(self):
        self.votar()
        for url in (self.url_participacion, self.url_habilitacion):
            with patch("core.models.Voto.objects.filter", side_effect=OperationalError("credencial privada")):
                respuesta = self.client.get(url)
            self.error(respuesta, 503, "SERVICE_UNAVAILABLE")
            self.assertNotIn("has_voted", respuesta.json())
            self.assertNotIn("credencial privada", respuesta.content.decode())
        self.assertTrue(self.client.get(self.url_participacion).json()["has_voted"])


@skipUnless(connection.vendor == "postgresql", "Requiere visibilidad transaccional real de PostgreSQL")
@override_settings(**AJUSTES)
class PruebasParticipacionEnVuelo(DatosVotacion, TransactionTestCase):
    def test_consulta_mientras_post_esta_en_vuelo_y_despues_de_commit(self):
        insertado = Event()
        permitir_commit = Event()
        cliente = Client()
        cliente.force_login(self.cuenta)

        def pausar(**kwargs):
            insertado.set()
            if not permitir_commit.wait(timeout=10):
                raise RuntimeError("La prueba no liberó la transacción")

        def confirmar():
            try:
                return self.votar(cliente=cliente)
            finally:
                connections.close_all()

        url = f"/api/events/{self.evento.pk}/participation/"
        post_save.connect(pausar, sender=Voto)
        try:
            with ThreadPoolExecutor(max_workers=1) as ejecutores:
                futuro = ejecutores.submit(confirmar)
                try:
                    self.assertTrue(insertado.wait(timeout=10))
                    provisional = self.client.get(url)
                    self.assertEqual(provisional.status_code, 200)
                    self.assertFalse(provisional.json()["has_voted"])
                finally:
                    permitir_commit.set()
                confirmacion = futuro.result(timeout=10)
        finally:
            post_save.disconnect(pausar, sender=Voto)
        self.assertEqual(confirmacion.status_code, 201)
        definitiva = self.client.get(url).json()
        self.assertTrue(definitiva["has_voted"])
        self.assertEqual(definitiva["vote"], confirmacion.json())
        self.assertEqual(self.votar().status_code, 200)
        self.assertEqual(Voto.objects.count(), 1)
