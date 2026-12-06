from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import OperationalError, connection, connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Cuenta, Evento, Proyecto, RegistroCambioEvento, Voto
from .servicios_resultados import autorizado_resultados, calcular_conteos, guardar_evento_auditado
from .tests_votacion import AJUSTES, DatosVotacion


@override_settings(**AJUSTES)
class PruebasResultados(DatosVotacion, TestCase):
    def setUp(self):
        super().setUp()
        self.admin = Cuenta.objects.create_superuser("resultados-admin@example.invalid", password="Clave-prueba-123!")
        self.operador = Cuenta.objects.create_user("resultados-operador@example.invalid", is_staff=True)
        self.operador.user_permissions.add(*Permission.objects.filter(codename__in=("view_evento", "change_evento", "ver_resultados_evento", "publicar_resultados_evento", "view_registrocambioevento")))
        self.evento.administradores_resultados.add(self.operador)
        self.otro = Proyecto.objects.create(evento=self.evento, titulo="Segundo", estado_publicacion="published", es_elegible=True)
        self.url_resultados = f"/api/events/{self.evento.pk}/results/"
        self.url_conteos = reverse("admin:core_evento_conteos", args=(self.evento.pk,))

    def crear_voto(self, proyecto=None, tipo="student", evento=None):
        cuenta = Cuenta.objects.create_user(f"{uuid4()}@example.invalid", rol=tipo or "client")
        return Voto.objects.create(evento=evento or self.evento, proyecto=proyecto or self.proyecto, cuenta=cuenta, tipo_votante=tipo, clave_idempotencia=uuid4())

    def configurar(self, *, publicar=False):
        self.evento.votacion_cierra = self.ahora
        self.evento.resultados_publicados = publicar
        guardar_evento_auditado(evento=self.evento, actor=self.admin)

    def test_public_vote_permite_conteo_anonimo_abierto_y_actualiza_totales(self):
        self.evento.public_vote = True
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.client.logout()
        datos = self.client.get(self.url_resultados).json()
        self.assertEqual(datos["results_visibility"], "published")
        self.assertEqual(sum(fila["vote_count"] for fila in datos["results"]), 0)
        voto = self.crear_voto()
        respuesta = self.client.get(self.url_resultados)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(sum(fila["vote_count"] for fila in respuesta.json()["results"]), 1)
        self.assertEqual(respuesta["Cache-Control"], "no-store")
        for secreto in (voto.cuenta.correo, str(voto.cuenta_id), str(voto.pk), str(voto.clave_idempotencia)):
            self.assertNotIn(secreto, respuesta.content.decode())
        evento = self.client.get(f"/api/events/{self.evento.pk}/").json()
        self.assertTrue(evento["public_vote"])
        self.assertEqual(evento["results_visibility"], "published")
        self.assertFalse(Evento.objects.get(pk=self.evento.pk).resultados_publicados)

    def test_desactivar_public_vote_revoca_acceso_anonimo_y_deja_acceso_privado(self):
        self.evento.public_vote = True
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.client.logout()
        self.assertEqual(self.client.get(self.url_resultados).status_code, 200)
        self.evento.public_vote = False
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.error(self.client.get(self.url_resultados), 401, "AUTH_REQUIRED")
        self.client.force_login(self.cuenta)
        self.error(self.client.get(self.url_resultados), 403, "RESULTS_PRIVATE")
        self.client.force_login(self.operador)
        respuesta = self.client.get(self.url_resultados)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["results_visibility"], "private")

    def test_conteo_publico_excluye_borradores_ocultos_y_calcula_rangos_publicos(self):
        self.evento.public_vote = True
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        oculto = Proyecto.objects.create(evento=self.evento, titulo="TITULO_PRIVADO", estado_publicacion="hidden")
        borrador = Proyecto.objects.create(evento=self.evento, titulo="BORRADOR_PRIVADO")
        for _ in range(3):
            self.crear_voto(proyecto=oculto)
        self.crear_voto(proyecto=borrador)
        self.crear_voto()
        self.client.logout()
        respuesta = self.client.get(self.url_resultados)
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn("TITULO_PRIVADO", respuesta.content.decode())
        self.assertNotIn("BORRADOR_PRIVADO", respuesta.content.decode())
        datos = respuesta.json()["results"]
        self.assertEqual(sum(fila["vote_count"] for fila in datos), 1)
        self.assertEqual(datos[0]["rank"], 1)
        self.assertEqual(len(datos), 2)

    def test_evento_no_publicado_oculta_conteo_aunque_public_vote_este_activo(self):
        self.client.logout()
        for estado in ("draft", "hidden"):
            Evento.objects.filter(pk=self.evento.pk).update(public_vote=True, estado_publicacion=estado)
            self.error(self.client.get(self.url_resultados), 404, "NOT_FOUND")

    def test_public_vote_exige_permiso_para_publicar_y_registra_cambio(self):
        limitado = Cuenta.objects.create_user("editor-evento@example.invalid", is_staff=True)
        limitado.user_permissions.add(Permission.objects.get(content_type__app_label="core", codename="change_evento"))
        self.evento.public_vote = True
        with self.assertRaises(PermissionDenied):
            guardar_evento_auditado(evento=self.evento, actor=limitado)
        self.assertFalse(Evento.objects.get(pk=self.evento.pk).public_vote)
        guardar_evento_auditado(evento=self.evento, actor=self.operador)
        cambio = RegistroCambioEvento.objects.get(evento=self.evento)
        self.assertEqual(cambio.cambios["public_vote"], {"antes": False, "despues": True})

    def test_checkbox_public_vote_en_admin_publica_conteo_sin_cerrar_votacion(self):
        self.client.force_login(self.admin)
        ruta = reverse("admin:core_evento_change", args=[self.evento.pk])
        self.assertContains(self.client.get(ruta), 'name="public_vote"')
        datos = {
            "titulo": self.evento.titulo, "descripcion": self.evento.descripcion,
            "estado_publicacion": "published", "zona_horaria": "America/Santiago", "public_vote": "on",
        }
        for campo in ("votacion_abre", "votacion_cierra"):
            fecha = getattr(self.evento, campo)
            datos[f"{campo}_0"] = fecha.strftime("%Y-%m-%d")
            datos[f"{campo}_1"] = fecha.strftime("%H:%M:%S")
        self.assertEqual(self.client.post(ruta, datos).status_code, 302)
        self.evento.refresh_from_db()
        self.assertTrue(self.evento.public_vote)
        self.assertFalse(self.evento.resultados_publicados)
        self.assertEqual(self.evento.estado_votacion(timezone.now()), "open")
        self.client.logout()
        self.assertEqual(self.client.get(self.url_resultados).status_code, 200)

    def test_api_privada_requiere_sesion_staff_permiso_y_asignacion(self):
        self.error(self.client.get(self.url_resultados), 403, "RESULTS_PRIVATE")
        self.client.logout()
        self.error(self.client.get(self.url_resultados), 401, "AUTH_REQUIRED")
        self.client.force_login(self.operador)
        self.assertEqual(self.client.get(self.url_resultados).status_code, 200)
        self.evento.administradores_resultados.clear()
        self.error(self.client.get(self.url_resultados), 403, "RESULTS_PRIVATE")
        self.evento.administradores_resultados.add(self.operador)
        self.operador.user_permissions.clear()
        self.error(self.client.get(self.url_resultados), 403, "RESULTS_PRIVATE")

    def test_conteos_suman_tipos_y_proyectos_cero_sin_duplicaciones(self):
        for tipo in ("student", "student", "client", "entrepreneur"):
            self.crear_voto(tipo=tipo)
        self.crear_voto(proyecto=self.otro, tipo="client")
        tercero = Proyecto.objects.create(evento=self.evento, titulo="Cero")
        with self.assertNumQueries(2):
            filas = calcular_conteos(self.evento)
        por_id = {fila["project_id"]: fila for fila in filas}
        self.assertEqual(por_id[str(self.proyecto.pk)]["counts_by_type"], {"student": 2, "entrepreneur": 1, "client": 1})
        self.assertEqual(sum(fila["vote_count"] for fila in filas), 5)
        self.assertEqual(por_id[str(tercero.pk)]["vote_count"], 0)
        self.assertTrue(all(fila["weighted_score"] == fila["vote_count"] for fila in filas))

    def test_otro_evento_y_votos_inconsistentes_no_se_mezclan(self):
        self.crear_voto()
        otro_evento = Evento.objects.create(periodo_academico=self.periodo, titulo="Ajeno", votacion_abre=self.evento.votacion_abre, votacion_cierra=self.evento.votacion_cierra)
        ajeno = Proyecto.objects.create(evento=otro_evento, titulo="Ajeno")
        self.crear_voto(proyecto=ajeno, evento=otro_evento)
        self.crear_voto(proyecto=ajeno)
        filas = calcular_conteos(self.evento)
        self.assertEqual(sum(fila["vote_count"] for fila in filas), 1)
        with self.assertRaises(ValidationError):
            self.configurar(publicar=True)

    def test_tipo_se_captura_al_votar_y_no_cambia_con_el_rol(self):
        self.assertEqual(self.votar().status_code, 201)
        Cuenta.objects.filter(pk=self.cuenta.pk).update(rol="client", is_active=False)
        filas = calcular_conteos(self.evento)
        fila = next(fila for fila in filas if fila["project_id"] == str(self.proyecto.pk))
        self.assertEqual(fila["counts_by_type"]["student"], 1)
        self.assertEqual(fila["counts_by_type"]["client"], 0)

    def test_votos_historicos_valen_uno_y_permiten_publicacion_sin_reclasificar(self):
        self.crear_voto(tipo=None)
        self.configurar(publicar=True)
        filas = calcular_conteos(self.evento)
        self.assertEqual(sum(fila["unknown_type_count"] for fila in filas), 1)
        self.assertEqual(sum(fila["weighted_score"] for fila in filas), 1)
        self.client.logout()
        respuesta = self.client.get(self.url_resultados)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["results"][0]["vote_count"], 1)

    def test_cada_tipo_vale_uno_y_empates_conservan_la_misma_cantidad(self):
        for tipo in ("student", "client"):
            self.crear_voto(tipo=tipo)
        for tipo in ("entrepreneur", None):
            self.crear_voto(proyecto=self.otro, tipo=tipo)
        tercero = Proyecto.objects.create(evento=self.evento, titulo="Tercero", estado_publicacion="published")
        self.crear_voto(proyecto=tercero, tipo="entrepreneur")
        self.configurar(publicar=True)
        filas = calcular_conteos(self.evento)
        self.assertEqual([fila["weighted_score"] for fila in filas], [2, 2, 1])
        self.assertEqual([fila["vote_count"] for fila in filas], [2, 2, 1])
        self.assertEqual([fila["rank"] for fila in filas], [1, 1, 3])
        self.client.logout()
        datos = self.client.get(self.url_resultados).json()
        self.assertEqual([fila["vote_count"] for fila in datos["results"]], [2, 2, 1])
        self.assertIn("Sin desempate", datos["methodology"]["tie_rule"])

    def test_cero_votos_no_declara_ganador_ni_empate(self):
        self.configurar()
        filas = calcular_conteos(self.evento)
        self.assertTrue(all(fila["vote_count"] == 0 and fila["rank"] is None for fila in filas))

    def test_publicacion_es_explicita_y_no_requiere_configurar_pesos(self):
        self.evento.votacion_cierra = self.ahora
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.client.logout()
        self.error(self.client.get(self.url_resultados), 401, "AUTH_REQUIRED")
        self.evento.resultados_publicados = True
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.assertEqual(self.client.get(self.url_resultados).status_code, 200)

    def test_resultados_publicados_son_agregados_y_coinciden_con_contrato(self):
        voto = self.crear_voto(tipo="client")
        self.configurar(publicar=True)
        self.client.logout()
        respuesta = self.client.get(self.url_resultados)
        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()
        self.assertEqual(set(datos), {"event_id", "results_visibility", "calculated_at", "methodology", "results"})
        self.assertEqual(datos["results_visibility"], "published")
        self.assertEqual(sum(fila["vote_count"] for fila in datos["results"]), 1)
        self.assertEqual(datos["results"][0]["weighted_score"], 1)
        self.assertIn("no-store", respuesta["Cache-Control"])
        for secreto in (str(voto.pk), str(voto.cuenta_id), voto.cuenta.correo, str(voto.clave_idempotencia)):
            self.assertNotIn(secreto, respuesta.content.decode())
        self.assertEqual(self.client.get(f"/api/events/{self.evento.pk}/").json()["results_visibility"], "published")

    def test_conteos_historicos_se_conservan_al_ocultar_proyecto(self):
        self.crear_voto()
        Proyecto.objects.filter(pk=self.proyecto.pk).update(estado_publicacion="hidden", es_elegible=False)
        filas = calcular_conteos(self.evento)
        self.assertEqual(sum(fila["vote_count"] for fila in filas), 1)
        with self.assertRaises(ValidationError):
            self.configurar(publicar=True)

    def test_publicacion_deja_de_entregar_resultados_si_configuracion_es_inconsistente(self):
        self.crear_voto()
        self.configurar(publicar=True)
        Proyecto.objects.filter(pk=self.proyecto.pk).update(estado_publicacion="hidden")
        self.client.logout()
        self.error(self.client.get(self.url_resultados), 409, "RESULTS_NOT_READY")

    def test_ventanas_invalidas_se_rechazan(self):
        self.evento.votacion_cierra = self.evento.votacion_abre
        with self.assertRaises(ValidationError):
            guardar_evento_auditado(evento=self.evento, actor=self.admin)

    def test_auditoria_guarda_antes_despues_actor_y_fecha_sin_ruido(self):
        anterior = self.evento.votacion_cierra
        self.evento.votacion_cierra += timedelta(hours=2)
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        registro = RegistroCambioEvento.objects.get(evento=self.evento)
        self.assertEqual(registro.actor, self.admin)
        self.assertEqual(registro.cambios, {"votacion_cierra": {"antes": anterior.isoformat(), "despues": self.evento.votacion_cierra.isoformat()}})
        self.assertIsNotNone(registro.creado_en)
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.assertEqual(RegistroCambioEvento.objects.count(), 1)
        with self.assertRaises(ValidationError):
            registro.save()
        with self.assertRaises(ValidationError):
            registro.delete()

    def test_fallo_de_auditoria_revierte_cambio_de_evento(self):
        anterior = self.evento.votacion_cierra
        self.evento.votacion_cierra += timedelta(hours=1)
        with patch("core.servicios_resultados.RegistroCambioEvento.objects.create", side_effect=RuntimeError("Fallo de auditoría")):
            with self.assertRaises(RuntimeError):
                guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.evento.refresh_from_db()
        self.assertEqual(self.evento.votacion_cierra, anterior)

    def test_permiso_de_editar_evento_no_concede_publicar_o_ver_conteos(self):
        self.evento.administradores_resultados.clear()
        self.assertFalse(autorizado_resultados(self.operador, self.evento))
        self.evento.resultados_publicados = True
        with self.assertRaises(PermissionDenied):
            guardar_evento_auditado(evento=self.evento, actor=self.operador)

    def test_dashboard_admin_es_privado_y_muestra_conteos_sin_votantes(self):
        self.crear_voto()
        self.client.force_login(self.operador)
        respuesta = self.client.get(self.url_conteos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Estudiantes")
        self.assertContains(respuesta, "Cada voto vale uno")
        self.assertIn("no-store", respuesta["Cache-Control"])
        self.evento.administradores_resultados.clear()
        self.assertEqual(self.client.get(self.url_conteos).status_code, 403)

    def test_admin_guarda_calendario_y_publicacion_con_auditoria(self):
        self.configurar()
        RegistroCambioEvento.objects.all().delete()
        self.client.force_login(self.admin)
        datos = {
            "titulo": self.evento.titulo, "descripcion": self.evento.descripcion,
            "estado_publicacion": "published", "zona_horaria": "America/Santiago",
            "votacion_abre_0": self.evento.votacion_abre.strftime("%Y-%m-%d"),
            "votacion_abre_1": self.evento.votacion_abre.strftime("%H:%M:%S"),
            "votacion_cierra_0": self.evento.votacion_cierra.strftime("%Y-%m-%d"),
            "votacion_cierra_1": self.evento.votacion_cierra.strftime("%H:%M:%S"),
            "resultados_publicados": "on", "administradores_resultados": [],
            "_save": "Guardar",
        }
        respuesta = self.client.post(reverse("admin:core_evento_change", args=(self.evento.pk,)), datos)
        self.assertEqual(respuesta.status_code, 302, respuesta.context and respuesta.context["adminform"].form.errors)
        self.evento.refresh_from_db()
        self.assertTrue(self.evento.resultados_publicados)
        registro = RegistroCambioEvento.objects.filter(evento=self.evento, cambios__has_key="resultados_publicados").first()
        self.assertEqual(registro.cambios["resultados_publicados"], {"antes": False, "despues": True})
        asignacion = RegistroCambioEvento.objects.filter(evento=self.evento, cambios__has_key="administradores_resultados").get()
        self.assertEqual(asignacion.cambios["administradores_resultados"], {"antes": [str(self.operador.pk)], "despues": []})

    def test_reabrir_exige_retirar_la_publicacion_y_registra_ambos_cambios(self):
        self.configurar(publicar=True)
        self.evento.votacion_cierra = self.ahora + timedelta(hours=2)
        with self.assertRaises(ValidationError):
            guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.evento.resultados_publicados = False
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        cambios = RegistroCambioEvento.objects.first().cambios
        self.assertIn("resultados_publicados", cambios)
        self.assertIn("votacion_cierra", cambios)

    def test_operador_sin_permiso_de_publicacion_no_puede_forzarlo_en_formulario(self):
        permiso = Permission.objects.get(codename="publicar_resultados_evento")
        self.operador.user_permissions.remove(permiso)
        self.client.force_login(self.operador)
        respuesta = self.client.get(reverse("admin:core_evento_change", args=(self.evento.pk,)))
        self.assertEqual(respuesta.status_code, 200)
        formulario = respuesta.context["adminform"].form
        self.assertNotIn("resultados_publicados", formulario.fields)
        self.assertNotIn("administradores_resultados", formulario.fields)
        self.assertIn("votacion_cierra", formulario.fields)

    def test_auditoria_no_se_puede_alterar_desde_admin(self):
        self.configurar()
        registro = RegistroCambioEvento.objects.first()
        self.client.force_login(self.admin)
        url = reverse("admin:core_registrocambioevento_change", args=(registro.pk,))
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {"cambios": "{}"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:core_registrocambioevento_delete", args=(registro.pk,))).status_code, 403)

    def test_ventana_guardada_por_admin_se_aplica_al_voto(self):
        self.evento.votacion_abre = self.ahora + timedelta(minutes=5)
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.error(self.votar(), 409, "EVENT_CLOSED")
        self.evento.votacion_abre = self.ahora - timedelta(hours=1)
        self.evento.votacion_cierra = self.ahora
        guardar_evento_auditado(evento=self.evento, actor=self.admin)
        self.error(self.votar(), 409, "EVENT_CLOSED")
        self.assertFalse(Voto.objects.exists())
        self.assertEqual(RegistroCambioEvento.objects.count(), 2)

    def test_permiso_de_resultados_en_me_requiere_asignacion_y_permiso(self):
        self.client.force_login(self.operador)
        self.assertIn("view_event_results", self.client.get("/api/me/").json()["permissions"])
        self.evento.administradores_resultados.clear()
        self.assertNotIn("view_event_results", self.client.get("/api/me/").json()["permissions"])

    def test_error_de_conteo_no_expone_datos_internos(self):
        self.client.force_login(self.operador)
        with patch("core.vistas_contenidos.calcular_conteos", side_effect=OperationalError("SQL y correo privado")):
            respuesta = self.client.get(self.url_resultados)
        self.error(respuesta, 503, "SERVICE_UNAVAILABLE")
        self.assertNotIn("SQL", respuesta.content.decode())
        self.assertEqual(respuesta["Cache-Control"], "no-store")


class PruebasMigracionResultados(TransactionTestCase):
    def test_validacion_global_conserva_altas_previas_sin_validar_otros_usuarios(self):
        origen = [("core", "0008_votos_iguales_sin_desempate")]
        executor = MigrationExecutor(connection)
        destino = executor.loader.graph.leaf_nodes("core")
        executor.migrate(origen)
        try:
            apps = executor.loader.project_state(origen).apps
            cuenta_model = apps.get_model("core", "Cuenta")
            habilitacion_model = apps.get_model("core", "HabilitacionVotoEvento")
            habilitada = cuenta_model.objects.create(correo="migrada@example.invalid")
            revocada = cuenta_model.objects.create(correo="revocada@example.invalid")
            admin = cuenta_model.objects.create(correo="admin-sin-validar@example.invalid", is_staff=True, is_superuser=True)
            evento_id = str(uuid4())
            habilitacion_model.objects.create(cuenta=habilitada, evento_id=evento_id, esta_habilitada=True)
            habilitacion_model.objects.create(cuenta=revocada, evento_id=evento_id, esta_habilitada=False)
        finally:
            MigrationExecutor(connection).migrate(destino)
        self.assertTrue(Cuenta.objects.get(pk=habilitada.pk).validado)
        self.assertFalse(Cuenta.objects.get(pk=revocada.pk).validado)
        self.assertFalse(Cuenta.objects.get(pk=admin.pk).validado)
        nueva = Cuenta.objects.create_user("nueva-sin-validar@example.invalid")
        self.assertFalse(nueva.validado)

    def test_retirar_pesos_conserva_evento_votos_y_auditoria(self):
        origen = [("core", "0007_administracion_resultados_evento")]
        executor = MigrationExecutor(connection)
        destino = executor.loader.graph.leaf_nodes("core")
        executor.migrate(origen)
        try:
            apps = executor.loader.project_state(origen).apps
            periodo = apps.get_model("core", "PeriodoAcademico").objects.create(codigo="IGUAL", nombre="Votos iguales")
            cuenta = apps.get_model("core", "Cuenta").objects.create(correo="igual@example.invalid", rol="client")
            ahora = timezone.now()
            evento = apps.get_model("core", "Evento").objects.create(periodo_academico=periodo, titulo="Conservado", estado_publicacion="published", votacion_abre=ahora - timedelta(hours=1), votacion_cierra=ahora, peso_cliente=9)
            proyecto = apps.get_model("core", "Proyecto").objects.create(evento=evento, titulo="Conservado", estado_publicacion="published")
            voto = apps.get_model("core", "Voto").objects.create(evento=evento, proyecto=proyecto, cuenta=cuenta, clave_idempotencia=uuid4(), tipo_votante=None)
            registro = apps.get_model("core", "RegistroCambioEvento").objects.create(evento=evento, actor=cuenta, cambios={"peso_cliente": {"antes": None, "despues": "9"}})
        finally:
            MigrationExecutor(connection).migrate(destino)
        actual = Evento.objects.get(pk=evento.pk)
        self.assertFalse(actual.resultados_publicados)
        self.assertFalse(hasattr(actual, "peso_cliente"))
        self.assertTrue(Voto.objects.filter(pk=voto.pk).exists())
        self.assertEqual(calcular_conteos(actual)[0]["weighted_score"], 1)
        self.assertEqual(RegistroCambioEvento.objects.get(pk=registro.pk).cambios, {"peso_cliente": {"antes": None, "despues": "9"}})

    def test_migracion_preserva_voto_historico_y_resultados_privados(self):
        origen = [("core", "0006_voto_transaccional")]
        executor = MigrationExecutor(connection)
        destino = executor.loader.graph.leaf_nodes("core")
        executor.migrate(origen)
        try:
            apps = executor.loader.project_state(origen).apps
            periodo = apps.get_model("core", "PeriodoAcademico").objects.create(codigo="HIST", nombre="Histórico")
            cuenta = apps.get_model("core", "Cuenta").objects.create(correo="historico@example.invalid", rol="client")
            ahora = timezone.now()
            evento = apps.get_model("core", "Evento").objects.create(periodo_academico=periodo, titulo="Histórico", votacion_abre=ahora - timedelta(hours=1), votacion_cierra=ahora)
            proyecto = apps.get_model("core", "Proyecto").objects.create(evento=evento, titulo="Histórico")
            voto = apps.get_model("core", "Voto").objects.create(evento=evento, proyecto=proyecto, cuenta=cuenta, clave_idempotencia=uuid4())
        finally:
            executor = MigrationExecutor(connection)
            executor.migrate(destino)
        actualizado = Voto.objects.get(pk=voto.pk)
        self.assertEqual(actualizado.cuenta_id, cuenta.pk)
        self.assertIsNone(actualizado.tipo_votante)
        evento_actualizado = Evento.objects.get(pk=evento.pk)
        self.assertFalse(evento_actualizado.resultados_publicados)
        self.assertEqual(sum(fila["vote_count"] for fila in calcular_conteos(evento_actualizado)), 1)


@skipUnless(connection.vendor == "postgresql", "Requiere bloqueos y claves foráneas de PostgreSQL")
@override_settings(**AJUSTES)
class PruebasCierreAuditadoConcurrente(DatosVotacion, TransactionTestCase):
    def test_cierre_auditado_y_voto_del_mismo_administrador_no_se_bloquean_mutuamente(self):
        self.cuenta.is_staff = True
        self.cuenta.is_superuser = True
        self.cuenta.save(update_fields=["is_staff", "is_superuser"])
        esperando_evento = Event()
        cliente = Client()
        cliente.force_login(self.cuenta)

        def detectar(execute, sql, params, many, context):
            if '"core_evento"' in sql and "FOR UPDATE" in sql:
                esperando_evento.set()
            return execute(sql, params, many, context)

        def votar():
            try:
                with connections["default"].execute_wrapper(detectar):
                    return self.votar(cliente=cliente)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as ejecutores:
            with transaction.atomic():
                Evento.objects.select_for_update().get(pk=self.evento.pk)
                futuro = ejecutores.submit(votar)
                self.assertTrue(esperando_evento.wait(timeout=10))
                self.evento.votacion_cierra = self.ahora
                guardar_evento_auditado(evento=self.evento, actor=self.cuenta)
            respuesta = futuro.result(timeout=10)
        self.error(respuesta, 409, "EVENT_CLOSED")
        self.assertFalse(Voto.objects.exists())
        self.assertTrue(RegistroCambioEvento.objects.filter(evento=self.evento, actor=self.cuenta).exists())
