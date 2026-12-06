from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone as utc
from threading import Barrier, Event
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, connections, transaction
from django.db.models.deletion import ProtectedError
from django.db.models.signals import post_save
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .modelos_contenidos import Publicacion
from .models import Carrera, Cuenta, Evento, HabilitacionVotoEvento, PerfilAcademico, PeriodoAcademico, Proyecto, Ramo, Voto
from .servicios_autenticacion import recuperar_acceso_manual
from .servicios_perfiles import corregir_perfil_academico


AJUSTES = {
    "MIDDLEWARE": [m for m in settings.MIDDLEWARE if "whitenoise" not in m],
    "STORAGES": {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}},
}


class DatosVotacion:
    def setUp(self):
        self.ahora = timezone.now()
        self.periodo = PeriodoAcademico.objects.create(codigo="VOTO", nombre="Período de prueba")
        self.carrera = Carrera.objects.create(codigo="VOTO", nombre="Carrera")
        self.ramo = Ramo.objects.create(carrera=self.carrera, periodo_academico=self.periodo, codigo="R1", nombre="Ramo")
        self.cuenta = Cuenta.objects.create_user("votante@example.invalid", validado=True, rol=Cuenta.Rol.ESTUDIANTE)
        self.perfil = PerfilAcademico.objects.create(cuenta=self.cuenta, periodo_academico=self.periodo, carrera=self.carrera, ramo=self.ramo, estado="confirmed", confirmado_en=self.ahora)
        self.evento = Evento.objects.create(periodo_academico=self.periodo, titulo="Evento", descripcion="Prueba", estado_publicacion="published", votacion_abre=self.ahora - timedelta(hours=1), votacion_cierra=self.ahora + timedelta(hours=1))
        self.proyecto = Proyecto.objects.create(evento=self.evento, titulo="Proyecto", resumen="Resumen", descripcion="Prueba", estado_publicacion="published", es_elegible=True)
        self.habilitacion = HabilitacionVotoEvento.objects.create(cuenta=self.cuenta, evento_id=str(self.evento.pk), esta_habilitada=True)
        self.clave = uuid4()
        self.url = f"/api/events/{self.evento.pk}/votes/"
        self.client.force_login(self.cuenta)

    def votar(self, *, cliente=None, clave=None, proyecto=None, **extra):
        return (cliente or self.client).post(self.url, {"project_id": str(proyecto or self.proyecto.pk), **extra}, content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(clave or self.clave))

    def error(self, respuesta, estado, codigo):
        self.assertEqual(respuesta.status_code, estado, respuesta.content)
        self.assertEqual(respuesta.json()["error"]["code"], codigo)


@override_settings(**AJUSTES)
class PruebasVotacion(DatosVotacion, TestCase):
    def test_creacion_y_replay_devuelven_mismo_recibo_sin_eleccion_ni_cuenta(self):
        primera = self.votar()
        segunda = self.votar()
        self.assertEqual(primera.status_code, 201)
        self.assertEqual(segunda.status_code, 200)
        self.assertEqual(primera.json(), segunda.json())
        self.assertEqual(set(primera.json()), {"vote_id", "event_id", "vote_status", "registered_at"})
        self.assertEqual(primera["Cache-Control"], "no-store")
        self.assertEqual(Voto.objects.count(), 1)
        estado = self.client.get(f"/api/events/{self.evento.pk}/eligibility/").json()
        self.assertEqual(estado["participation_status"], "voted")
        self.assertFalse(estado["can_vote"])
        self.assertIn("ALREADY_VOTED", estado["reason_codes"])

    def test_otra_clave_y_conflicto_de_carga(self):
        self.votar()
        self.error(self.votar(clave=uuid4()), 409, "ALREADY_VOTED")
        self.error(self.votar(proyecto=uuid4()), 409, "IDEMPOTENCY_CONFLICT")
        self.assertEqual(Voto.objects.count(), 1)

    def test_replay_despues_de_cierre_revocacion_y_ocultacion_del_proyecto(self):
        original = self.votar().json()
        Evento.objects.filter(pk=self.evento.pk).update(votacion_cierra=self.ahora)
        Cuenta.objects.filter(pk=self.cuenta.pk).update(validado=False)
        Proyecto.objects.filter(pk=self.proyecto.pk).update(estado_publicacion="hidden", es_elegible=False)
        replay = self.votar()
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json(), original)
        self.error(self.votar(clave=uuid4()), 409, "ALREADY_VOTED")

    def test_autenticacion_csrf_y_sesion_expirada(self):
        self.error(self.votar(cliente=Client()), 401, "AUTH_REQUIRED")
        seguro = Client(enforce_csrf_checks=True)
        seguro.force_login(self.cuenta)
        self.error(self.votar(cliente=seguro), 403, "CSRF_FAILED")
        token = seguro.get("/api/auth/csrf/").json()["csrf_token"]
        respuesta = seguro.post(self.url, {"project_id": str(self.proyecto.pk)}, content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(self.clave), HTTP_X_CSRFTOKEN=token)
        self.assertEqual(respuesta.status_code, 201)
        sesion = self.client.session
        sesion.set_expiry(timezone.now() - timedelta(seconds=1))
        sesion.save()
        self.error(self.votar(), 401, "AUTH_REQUIRED")

    def test_cuenta_inactiva_no_puede_votar(self):
        Cuenta.objects.filter(pk=self.cuenta.pk).update(is_active=False)
        self.error(self.votar(), 401, "AUTH_REQUIRED")
        self.assertFalse(Voto.objects.exists())

    def test_campos_y_formatos_estrictos(self):
        for extra in ({"user_id": str(uuid4())}, {"vote_id": str(uuid4())}):
            self.error(self.votar(**extra), 400, "INVALID_REQUEST")
        for cuerpo, clave in (({}, str(uuid4())), ({"project_id": []}, str(uuid4())), ({"project_id": "invalido"}, str(uuid4())), ({"project_id": str(self.proyecto.pk)}, "")):
            respuesta = self.client.post(self.url, cuerpo, content_type="application/json", HTTP_IDEMPOTENCY_KEY=clave)
            self.error(respuesta, 400, "INVALID_REQUEST")
        self.assertFalse(Voto.objects.exists())

    def test_habilitacion_explicita_incluso_para_staff(self):
        HabilitacionVotoEvento.objects.all().delete()
        Cuenta.objects.filter(pk=self.cuenta.pk).update(is_staff=True, is_superuser=True, validado=False)
        self.error(self.votar(), 403, "NOT_ENABLED")
        self.assertFalse(Voto.objects.exists())

    def test_estudiante_validado_no_requiere_perfil_ni_habilitaciones(self):
        self.perfil.delete()
        HabilitacionVotoEvento.objects.all().delete()
        self.assertEqual(self.votar().status_code, 201)
        self.assertEqual(Voto.objects.count(), 1)

    def test_validacion_global_permite_un_voto_en_cada_periodo_sin_otras_altas(self):
        self.perfil.delete()
        HabilitacionVotoEvento.objects.all().delete()
        periodo = PeriodoAcademico.objects.create(codigo="NUEVO", nombre="Nuevo período")
        evento = Evento.objects.create(periodo_academico=periodo, titulo="Nuevo evento", estado_publicacion="published", votacion_abre=self.evento.votacion_abre, votacion_cierra=self.evento.votacion_cierra)
        proyecto = Proyecto.objects.create(evento=evento, titulo="Nuevo", estado_publicacion="published", es_elegible=True)
        self.assertEqual(self.votar().status_code, 201)
        respuesta = self.client.post(f"/api/events/{evento.pk}/votes/", {"project_id": str(proyecto.pk)}, content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        self.assertEqual(respuesta.status_code, 201)
        self.error(self.votar(clave=uuid4()), 409, "ALREADY_VOTED")
        self.assertEqual(Voto.objects.filter(cuenta=self.cuenta).count(), 2)

    def test_habilitacion_antigua_no_sustituye_la_validacion_global(self):
        Cuenta.objects.filter(pk=self.cuenta.pk).update(validado=False)
        self.error(self.votar(), 403, "NOT_ENABLED")
        self.assertFalse(self.client.get(f"/api/events/{self.evento.pk}/eligibility/").json()["can_vote"])
        self.assertFalse(Voto.objects.exists())

    def test_externo_sin_perfil_y_estudiante_de_otro_ramo_pueden_votar(self):
        otro = Ramo.objects.create(carrera=self.carrera, periodo_academico=self.periodo, codigo="R2", nombre="Otro ramo")
        Proyecto.objects.filter(pk=self.proyecto.pk).update(ramo=otro)
        self.assertEqual(self.votar().status_code, 201)
        externo = Cuenta.objects.create_user("externo@example.invalid", validado=True, rol="client")
        HabilitacionVotoEvento.objects.create(cuenta=externo, evento_id=str(self.evento.pk), esta_habilitada=True)
        self.client.force_login(externo)
        self.assertEqual(self.votar().status_code, 201)
        self.assertEqual(Voto.objects.count(), 2)

    def test_perfil_academico_no_condiciona_voto_de_cuenta_validada(self):
        otro_periodo = PeriodoAcademico.objects.create(codigo="OTRO", nombre="Otro período")
        ramo = Ramo.objects.create(carrera=self.carrera, periodo_academico=otro_periodo, codigo="OTRO", nombre="Otro ramo")
        # Simula datos inconsistentes ingresados fuera del flujo de confirmación.
        PerfilAcademico.objects.filter(pk=self.perfil.pk).update(ramo=ramo)
        self.assertEqual(self.votar().status_code, 201)
        self.assertEqual(Voto.objects.count(), 1)

    def test_proyecto_oculto_borrador_inexistente_o_ajeno(self):
        for estado in (Publicacion.OCULTO, Publicacion.BORRADOR):
            Proyecto.objects.filter(pk=self.proyecto.pk).update(estado_publicacion=estado)
            self.error(self.votar(), 404, "NOT_FOUND")
        self.error(self.votar(proyecto=uuid4()), 404, "NOT_FOUND")
        otro = Evento.objects.create(periodo_academico=self.periodo, titulo="Otro", votacion_abre=self.evento.votacion_abre, votacion_cierra=self.evento.votacion_cierra)
        Proyecto.objects.filter(pk=self.proyecto.pk).update(estado_publicacion="published", evento=otro)
        self.error(self.votar(), 404, "NOT_FOUND")
        self.assertFalse(Voto.objects.exists())

    def test_proyecto_no_elegible_y_evento_no_publicado(self):
        Proyecto.objects.filter(pk=self.proyecto.pk).update(es_elegible=False)
        self.error(self.votar(), 422, "PROJECT_NOT_ELIGIBLE")
        Evento.objects.filter(pk=self.evento.pk).update(estado_publicacion="hidden")
        self.error(self.votar(), 404, "NOT_FOUND")
        self.assertFalse(Voto.objects.exists())

    def test_ventana_inclusiva_apertura_exclusiva_cierre_en_verano_e_invierno(self):
        for mes in (1, 7):
            apertura = datetime(2026, mes, 10, 10, tzinfo=ZoneInfo("America/Santiago"))
            cierre = apertura + timedelta(hours=1)
            Evento.objects.filter(pk=self.evento.pk).update(votacion_abre=apertura, votacion_cierra=cierre)
            for instante in (apertura - timedelta(microseconds=1), cierre, cierre + timedelta(microseconds=1)):
                with patch("core.servicios_votacion.timezone.now", return_value=instante.astimezone(utc.utc)):
                    self.error(self.votar(), 409, "EVENT_CLOSED")
            # Cada iteración se revierte para volver a probar la misma cuenta/evento.
            with transaction.atomic():
                with patch("core.servicios_votacion.timezone.now", return_value=apertura.astimezone(utc.utc)):
                    self.assertEqual(self.votar().status_code, 201)
                transaction.set_rollback(True)

    def test_revalida_reloj_tras_bloquear_proyecto(self):
        with patch("core.servicios_votacion.timezone.now", side_effect=[self.ahora, self.evento.votacion_cierra]):
            self.error(self.votar(), 409, "EVENT_CLOSED")
        self.assertFalse(Voto.objects.exists())

    def test_fallo_despues_del_insert_revierte_y_permite_reintento(self):
        def fallar(**kwargs):
            raise RuntimeError("Fallo de prueba después del INSERT")
        post_save.connect(fallar, sender=Voto)
        try:
            self.error(self.votar(), 500, "INTERNAL_ERROR")
        finally:
            post_save.disconnect(fallar, sender=Voto)
        self.assertFalse(Voto.objects.exists())
        self.assertEqual(self.votar().status_code, 201)

    def test_unicidad_en_base_y_proteccion_de_relaciones(self):
        self.votar()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Voto.objects.bulk_create([Voto(cuenta=self.cuenta, evento=self.evento, proyecto=self.proyecto, clave_idempotencia=uuid4())])
        for objeto in (self.cuenta, self.proyecto, self.evento):
            with self.assertRaises(ProtectedError):
                objeto.delete()

    def test_correccion_recuperacion_y_cambio_de_rol_conservan_voto(self):
        recibo = self.votar().json()
        actor = Cuenta.objects.create_superuser("operador@example.invalid", password="Clave-prueba-admin-123!")
        ramo = Ramo.objects.create(carrera=self.carrera, periodo_academico=self.periodo, codigo="R2", nombre="Corregido")
        corregir_perfil_academico(perfil=self.perfil, actor=actor, carrera=self.carrera, ramo=ramo, motivo="Corrección verificada")
        self.error(self.votar(clave=uuid4()), 409, "ALREADY_VOTED")
        recuperar_acceso_manual(cuenta=self.cuenta, actor=actor, nueva_clave="Clave-nueva-segura-123!", motivo="Identidad verificada", identidad_verificada=True)
        self.error(self.votar(), 401, "AUTH_REQUIRED")
        self.client.force_login(self.cuenta)
        Cuenta.objects.filter(pk=self.cuenta.pk).update(rol="entrepreneur")
        self.error(self.votar(clave=uuid4()), 409, "ALREADY_VOTED")
        self.assertEqual(self.votar().json(), recibo)
        self.assertEqual(Voto.objects.count(), 1)

    def test_otra_cuenta_y_otro_evento_tienen_participacion_independiente(self):
        self.assertEqual(self.votar().status_code, 201)
        otro = Evento.objects.create(periodo_academico=self.periodo, titulo="Otro", estado_publicacion="published", votacion_abre=self.evento.votacion_abre, votacion_cierra=self.evento.votacion_cierra)
        proyecto = Proyecto.objects.create(evento=otro, titulo="Otro", estado_publicacion="published", es_elegible=True)
        HabilitacionVotoEvento.objects.create(cuenta=self.cuenta, evento_id=str(otro.pk), esta_habilitada=True)
        self.url = f"/api/events/{otro.pk}/votes/"
        self.assertEqual(self.votar(proyecto=proyecto.pk).status_code, 201)
        self.assertEqual(Voto.objects.count(), 2)

    def test_interfaces_no_permiten_editar_eliminar_o_crear_votos_manuales(self):
        self.votar()
        voto = Voto.objects.get()
        with self.assertRaises(ValidationError):
            voto.save()
        with self.assertRaises(ValidationError):
            voto.delete()
        for metodo in (self.client.put, self.client.patch, self.client.delete):
            self.error(metodo(self.url, {}, content_type="application/json"), 405, "METHOD_NOT_ALLOWED")
        admin = Cuenta.objects.create_superuser("admin-votos@example.invalid", password="Clave-segura-123!")
        self.client.force_login(admin)
        for ruta in ("", "add/", f"{voto.pk}/change/", f"{voto.pk}/delete/"):
            self.assertEqual(self.client.get(f"/admin/core/voto/{ruta}").status_code, 403)
        self.assertEqual(Voto.objects.count(), 1)


@skipUnless(connection.vendor == "postgresql", "Requiere bloqueos reales de PostgreSQL")
@override_settings(**AJUSTES)
class PruebasConcurrenciaVotacion(DatosVotacion, TransactionTestCase):
    def solicitudes_simultaneas(self, claves, proyectos=None):
        barrera = Barrier(len(claves))
        clientes = [Client() for _ in claves]
        for cliente in clientes:
            cliente.force_login(self.cuenta)

        def ejecutar(i):
            try:
                barrera.wait(timeout=10)
                respuesta = self.votar(cliente=clientes[i], clave=claves[i], proyecto=proyectos[i] if proyectos else None)
                return respuesta.status_code, respuesta.json()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(claves)) as ejecutores:
            return list(ejecutores.map(ejecutar, range(len(claves))))

    def test_intenciones_distintas_dejan_exactamente_un_voto(self):
        respuestas = self.solicitudes_simultaneas([uuid4() for _ in range(4)])
        self.assertEqual(sorted(estado for estado, _ in respuestas), [201, 409, 409, 409])
        self.assertEqual(Voto.objects.count(), 1)
        self.assertTrue(all(cuerpo["error"]["code"] == "ALREADY_VOTED" for estado, cuerpo in respuestas if estado == 409))

    def test_misma_intencion_simultanea_recupera_mismo_recibo(self):
        respuestas = self.solicitudes_simultaneas([self.clave] * 4)
        self.assertEqual(sorted(estado for estado, _ in respuestas), [200, 200, 200, 201])
        self.assertTrue(all(cuerpo == respuestas[0][1] for _, cuerpo in respuestas))
        self.assertEqual(Voto.objects.count(), 1)

    def test_misma_clave_con_otro_proyecto_no_sustituye_el_voto(self):
        otro = Proyecto.objects.create(evento=self.evento, titulo="Otro", estado_publicacion="published", es_elegible=True)
        respuestas = self.solicitudes_simultaneas([self.clave] * 2, [self.proyecto.pk, otro.pk])
        self.assertEqual(sorted(estado for estado, _ in respuestas), [201, 409])
        self.assertEqual(next(cuerpo for estado, cuerpo in respuestas if estado == 409)["error"]["code"], "IDEMPOTENCY_CONFLICT")
        self.assertEqual(Voto.objects.count(), 1)

    def comprobar_edicion_concurrente(self, modelo, pk, cambios, codigo, estado):
        intentando_bloquear = Event()
        cliente = Client()
        cliente.force_login(self.cuenta)

        def consulta(execute, sql, params, many, context):
            if f'"{modelo._meta.db_table}"' in sql and ("FOR UPDATE" in sql or "FOR NO KEY UPDATE" in sql):
                intentando_bloquear.set()
            return execute(sql, params, many, context)

        def votar():
            try:
                with connections["default"].execute_wrapper(consulta):
                    return self.votar(cliente=cliente)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as ejecutores:
            with transaction.atomic():
                modelo.objects.select_for_update().get(pk=pk)
                futuro = ejecutores.submit(votar)
                self.assertTrue(intentando_bloquear.wait(timeout=10))
                modelo.objects.filter(pk=pk).update(**cambios)
            respuesta = futuro.result(timeout=10)
        self.error(respuesta, estado, codigo)
        self.assertFalse(Voto.objects.exists())

    def test_cierre_concurrente_se_revalida_tras_esperar_bloqueo(self):
        self.comprobar_edicion_concurrente(Evento, self.evento.pk, {"votacion_cierra": self.ahora}, "EVENT_CLOSED", 409)

    def test_revocacion_de_validacion_concurrente_bloquea_el_voto(self):
        self.comprobar_edicion_concurrente(Cuenta, self.cuenta.pk, {"validado": False}, "NOT_ENABLED", 403)

    def test_ocultacion_concurrente_se_revalida_tras_esperar_bloqueo(self):
        self.comprobar_edicion_concurrente(Proyecto, self.proyecto.pk, {"estado_publicacion": "hidden"}, "NOT_FOUND", 404)

    def test_retirada_elegibilidad_concurrente_se_revalida(self):
        self.comprobar_edicion_concurrente(Proyecto, self.proyecto.pk, {"es_elegible": False}, "PROJECT_NOT_ELIGIBLE", 422)
