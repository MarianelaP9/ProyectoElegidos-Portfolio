"""KAN-27: voto real con sesión/CSRF, operaciones administrativas y PostgreSQL."""

import json
import logging
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from django.contrib.auth.models import Permission
from django.db import connection, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings, tag
from django.urls import reverse
from django.utils import timezone

from .models import (
    AuditoriaCuenta, Carrera, Cuenta, Evento, HabilitacionVotoEvento,
    PerfilAcademico, PeriodoAcademico, Proyecto, Ramo, RegistroCambioEvento,
    RegistroCorreccionPerfil, RegistroRecuperacionCuenta, Voto,
)
from .tests_kan27_cuentas_perfiles import enviar_json, token_csrf


AJUSTES_ESTATICOS = {"STORAGES": {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}}


def crear_escenario(destino):
    """Solo datos ficticios; se reutiliza entre casos aislados y transaccionales."""
    destino.clave = secrets.token_urlsafe(30)
    destino.cuentas = {}
    for nombre, rol, staff in (
        ("estudiante", "student", False), ("cliente", "client", False),
        ("emprendedor", "entrepreneur", False), ("editor", "student", True),
        ("operador", "student", True), ("resultados", "student", True),
    ):
        destino.cuentas[nombre] = Cuenta.objects.create_user(
            correo=f"kan27-voto-{nombre}@example.invalid", password=destino.clave,
            nombre_visible=f"Cuenta ficticia {nombre}", rol=rol, is_staff=staff,
        )
    destino.cuentas["admin"] = Cuenta.objects.create_superuser(
        correo="kan27-voto-admin@example.invalid", password=destino.clave, nombre_visible="Administrador ficticio",
    )
    for nombre, permisos in (
        ("editor", ("view_proyecto", "change_proyecto")),
        ("operador", ("change_cuenta", "change_perfilacademico")),
        ("resultados", ("view_evento", "change_evento", "ver_resultados_evento", "publicar_resultados_evento")),
    ):
        destino.cuentas[nombre].user_permissions.set(Permission.objects.filter(
            content_type__app_label="core", codename__in=permisos,
        ))
    destino.periodo = PeriodoAcademico.objects.create(codigo="QA-K27-VOTO", nombre="Período ficticio")
    destino.carrera = Carrera.objects.create(codigo="QA-K27-VOTO", nombre="Carrera ficticia")
    destino.ramos = [Ramo.objects.create(
        carrera=destino.carrera, periodo_academico=destino.periodo, codigo=str(i), nombre=f"Ramo ficticio {i}",
    ) for i in range(2)]
    ahora = timezone.now()
    destino.eventos = [Evento.objects.create(
        periodo_academico=destino.periodo, titulo=f"Evento ficticio {i}", descripcion="Convocatoria ficticia",
        estado_publicacion="published", votacion_abre=ahora - timedelta(hours=2),
        votacion_cierra=ahora + timedelta(hours=2),
    ) for i in range(2)]
    destino.evento = destino.eventos[0]
    destino.evento.administradores_resultados.add(destino.cuentas["resultados"])
    destino.proyectos = [Proyecto.objects.create(
        evento=destino.evento, titulo=f"Proyecto ficticio {i}", resumen="Resumen autorizado",
        descripcion="Descripción autorizada", estado_publicacion="published", es_elegible=True,
    ) for i in range(2)]
    destino.proyecto_ajeno = Proyecto.objects.create(
        evento=destino.eventos[1], titulo="Proyecto de otro evento", estado_publicacion="published", es_elegible=True,
    )
    destino.borrador = Proyecto.objects.create(
        evento=destino.evento, editor=destino.cuentas["editor"], titulo="MARCADOR_BORRADOR_KAN27",
        resumen="MARCADOR_RESUMEN_PRIVADO", descripcion="MARCADOR_DESCRIPCION_PRIVADA",
    )
    destino.perfil = PerfilAcademico.objects.create(
        cuenta=destino.cuentas["estudiante"], periodo_academico=destino.periodo,
        carrera=destino.carrera, ramo=destino.ramos[0], estado="confirmed", confirmado_en=ahora,
    )
    destino.cuentas["estudiante"].validado = True
    destino.cuentas["estudiante"].save(update_fields=["validado"])
    destino.habilitacion = HabilitacionVotoEvento.objects.create(
        cuenta=destino.cuentas["estudiante"], evento_id=str(destino.evento.pk), esta_habilitada=True,
    )


class RecorridoVotacion:
    def cliente_para(self, nombre="estudiante", clave=None):
        cliente = Client(enforce_csrf_checks=True)
        if nombre:
            respuesta = enviar_json(cliente, "post", "/api/auth/login/", {
                "login": self.cuentas[nombre].correo, "password": clave or self.clave,
            })
            self.assertEqual(respuesta.status_code, 200)
        return cliente

    def votar(self, cliente, clave=None, proyecto=None, evento=None):
        return enviar_json(cliente, "post", f"/api/events/{(evento or self.evento).pk}/votes/", {
            "project_id": str((proyecto or self.proyectos[0]).pk),
        }, HTTP_IDEMPOTENCY_KEY=str(clave or uuid4()))

    def error(self, respuesta, estado, codigo):
        self.assertEqual(respuesta.status_code, estado)
        self.assertEqual(respuesta.json()["error"]["code"], codigo)
        self.assertIn("no-store", respuesta["Cache-Control"])

    def guardar_evento(self, cliente, *, cierre=None, publicar=False):
        datos = {
            "titulo": self.evento.titulo, "descripcion": self.evento.descripcion,
            "estado_publicacion": "published", "zona_horaria": "America/Santiago",
            "administradores_resultados": [str(self.cuentas["resultados"].pk)],
        }
        for campo, fecha in (("votacion_abre", self.evento.votacion_abre), ("votacion_cierra", cierre or self.evento.votacion_cierra)):
            datos[f"{campo}_0"] = fecha.strftime("%Y-%m-%d")
            datos[f"{campo}_1"] = fecha.strftime("%H:%M:%S")
        if publicar:
            datos["resultados_publicados"] = "on"
        respuesta = cliente.post(
            reverse("admin:core_evento_change", args=[self.evento.pk]), datos,
            HTTP_X_CSRFTOKEN=token_csrf(cliente),
        )
        self.assertEqual(respuesta.status_code, 302)
        self.evento.refresh_from_db()


@tag("kan27")
@override_settings(**AJUSTES_ESTATICOS)
class PruebasRecorridoVotoKAN27(RecorridoVotacion, TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_escenario(cls)

    def test_login_y_csrf_reales_protegen_confirmacion_y_recibo(self):
        self.error(self.votar(self.cliente_para(None)), 401, "AUTH_REQUIRED")
        cliente = self.cliente_para()
        ruta = f"/api/events/{self.evento.pk}/votes/"
        respuesta = cliente.post(ruta, {"project_id": str(self.proyectos[0].pk)}, content_type="application/json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        self.error(respuesta, 403, "CSRF_FAILED")
        self.assertFalse(Voto.objects.exists())
        respuesta = self.votar(cliente)
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(set(respuesta.json()), {"vote_id", "event_id", "vote_status", "registered_at"})
        self.assertEqual(Voto.objects.get().cuenta_id, self.cuentas["estudiante"].pk)

    def test_sin_habilitacion_no_vota_ningun_rol_ni_el_superusuario(self):
        Cuenta.objects.all().update(validado=False)
        for nombre in self.cuentas:
            with self.subTest(rol=nombre):
                self.error(self.votar(self.cliente_para(nombre)), 403, "NOT_ENABLED")
        self.assertFalse(Voto.objects.exists())
        for nombre in ("cliente", "emprendedor"):
            Cuenta.objects.filter(pk=self.cuentas[nombre].pk).update(validado=True)
            HabilitacionVotoEvento.objects.create(cuenta=self.cuentas[nombre], evento_id=str(self.evento.pk), esta_habilitada=True)
            self.assertEqual(self.votar(self.cliente_para(nombre)).status_code, 201)
            self.assertFalse(PerfilAcademico.objects.filter(cuenta=self.cuentas[nombre]).exists())

    def test_recuperacion_admin_y_nuevo_login_conservan_voto_y_no_permiten_otro(self):
        cliente = self.cliente_para()
        clave_intencion = uuid4()
        original = self.votar(cliente, clave_intencion).json()
        antes = Voto.objects.values().get()
        cuenta = self.cuentas["estudiante"]
        operador = self.cliente_para("operador")
        respuesta = operador.post(
            reverse("admin:core_cuenta_recuperar", args=[cuenta.pk]),
            {"motivo": "Recuperación ficticia con voto previo", "identidad_verificada": "on"},
            HTTP_X_CSRFTOKEN=token_csrf(operador), follow=True,
        )
        self.assertEqual(respuesta.status_code, 200)
        avisos = " ".join(str(m) for m in respuesta.context["messages"])
        coincidencia = re.search(r"Credencial temporal: ([A-Za-z0-9_-]+)", avisos)
        self.assertIsNotNone(coincidencia)
        temporal = coincidencia.group(1)
        self.error(self.votar(cliente), 401, "AUTH_REQUIRED")
        anonimo = self.cliente_para(None)
        self.error(enviar_json(anonimo, "post", "/api/auth/login/", {"login": cuenta.correo, "password": self.clave}), 401, "INVALID_CREDENTIALS")
        recuperado = self.cliente_para(clave=temporal)
        nueva = secrets.token_urlsafe(32)
        cambio = enviar_json(recuperado, "post", "/api/auth/change-password/", {"current_password": temporal, "new_password": nueva})
        self.assertEqual(cambio.status_code, 200)
        nuevo_login = self.cliente_para(clave=nueva)
        self.error(self.votar(nuevo_login), 409, "ALREADY_VOTED")
        self.assertEqual(self.votar(nuevo_login, clave_intencion).json(), original)
        self.assertEqual(Voto.objects.values().get(), antes)
        self.assertEqual(RegistroRecuperacionCuenta.objects.get().cuenta_id, cuenta.pk)
        self.assertEqual(PerfilAcademico.objects.get().pk, self.perfil.pk)
        for secreto in (temporal, nueva, self.clave):
            self.assertNotIn(secreto, json.dumps(list(AuditoriaCuenta.objects.values()), default=str))

    def test_correccion_de_ramo_y_cambio_de_rol_desde_admin_conservan_el_mismo_voto(self):
        cliente = self.cliente_para()
        self.assertEqual(self.votar(cliente).status_code, 201)
        antes = Voto.objects.values().get()
        operador = self.cliente_para("operador")
        respuesta = operador.post(
            reverse("admin:core_perfilacademico_corregir", args=[self.perfil.pk]),
            {"carrera": str(self.carrera.pk), "ramo": str(self.ramos[1].pk), "motivo": "Corrección ficticia con voto previo"},
            HTTP_X_CSRFTOKEN=token_csrf(operador),
        )
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(RegistroCorreccionPerfil.objects.get().ramo_nuevo_id, self.ramos[1].pk)
        self.error(self.votar(cliente), 409, "ALREADY_VOTED")
        cuenta = self.cuentas["estudiante"]
        fecha = timezone.localtime(cuenta.fecha_registro)
        respuesta = operador.post(
            reverse("admin:core_cuenta_change", args=[cuenta.pk]),
            {"correo": cuenta.correo, "nombre_visible": cuenta.nombre_visible, "validado": "on", "rol": "entrepreneur",
             "fecha_registro_0": fecha.strftime("%Y-%m-%d"), "fecha_registro_1": fecha.strftime("%H:%M:%S")},
            HTTP_X_CSRFTOKEN=token_csrf(operador),
        )
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(cliente.get("/api/me/").json()["role"], "entrepreneur")
        self.error(self.votar(cliente), 409, "ALREADY_VOTED")
        self.assertEqual(Voto.objects.values().get(), antes)

    def test_reintento_tras_respuesta_perdida_cierre_y_retiro_recupera_recibo_original(self):
        cliente = self.cliente_para()
        clave_intencion = uuid4()
        self.assertEqual(self.votar(cliente, clave_intencion).status_code, 201)
        antes = Voto.objects.values().get()
        self.guardar_evento(self.cliente_para("admin"), cierre=timezone.now() - timedelta(minutes=1))
        Cuenta.objects.filter(pk=self.cuentas["estudiante"].pk).update(validado=False)
        Proyecto.objects.filter(pk=self.proyectos[0].pk).update(estado_publicacion="hidden", es_elegible=False)
        estado = cliente.get(f"/api/events/{self.evento.pk}/participation/").json()
        self.assertTrue(estado["has_voted"])
        repetido = self.votar(cliente, clave_intencion)
        self.assertEqual(repetido.status_code, 200)
        self.assertEqual(repetido.json(), estado["vote"])
        self.error(self.votar(cliente), 409, "ALREADY_VOTED")
        self.error(self.votar(cliente, clave_intencion, self.proyectos[1]), 409, "IDEMPOTENCY_CONFLICT")
        self.assertEqual(Voto.objects.values().get(), antes)

    def test_desactivar_rehabilitar_y_reingresar_no_reinicia_la_participacion(self):
        cliente = self.cliente_para()
        self.assertEqual(self.votar(cliente).status_code, 201)
        antes = Voto.objects.values().get()
        operador = self.cliente_para("operador")
        for accion in ("deshabilitar", "habilitar"):
            respuesta = operador.post(
                reverse("admin:core_cuenta_changelist"),
                {"action": accion, "_selected_action": str(self.cuentas["estudiante"].pk)},
                HTTP_X_CSRFTOKEN=token_csrf(operador),
            )
            self.assertEqual(respuesta.status_code, 302)
            if accion == "deshabilitar":
                self.error(self.votar(cliente), 401, "AUTH_REQUIRED")
        self.error(self.votar(self.cliente_para()), 409, "ALREADY_VOTED")
        self.assertEqual(Voto.objects.values().get(), antes)

    def test_ventana_publicacion_y_elegibilidad_rechazan_votos_sin_escrituras(self):
        cliente = self.cliente_para()
        ahora = timezone.now()
        for abre, cierra in ((ahora + timedelta(hours=1), ahora + timedelta(hours=2)), (ahora - timedelta(hours=2), ahora - timedelta(hours=1))):
            Evento.objects.filter(pk=self.evento.pk).update(votacion_abre=abre, votacion_cierra=cierra)
            self.error(self.votar(cliente), 409, "EVENT_CLOSED")
        Evento.objects.filter(pk=self.evento.pk).update(votacion_abre=ahora - timedelta(hours=2), votacion_cierra=ahora + timedelta(hours=2))
        Proyecto.objects.filter(pk=self.proyectos[0].pk).update(es_elegible=False)
        self.error(self.votar(cliente), 422, "PROJECT_NOT_ELIGIBLE")
        Proyecto.objects.filter(pk=self.proyectos[0].pk).update(es_elegible=True, estado_publicacion="hidden")
        self.error(self.votar(cliente), 404, "NOT_FOUND")
        Evento.objects.filter(pk=self.evento.pk).update(estado_publicacion="hidden")
        self.error(self.votar(cliente), 404, "NOT_FOUND")
        self.assertFalse(Voto.objects.exists())

    def test_editor_no_lee_votos_ajenos_ni_conteos_privados_por_api_o_admin(self):
        self.assertEqual(self.votar(self.cliente_para()).status_code, 201)
        voto = Voto.objects.get()
        for nombre in ("editor", "cliente", "emprendedor", "operador"):
            cliente = self.cliente_para(nombre)
            with self.subTest(rol=nombre):
                propia = cliente.get(f"/api/events/{self.evento.pk}/participation/")
                self.assertFalse(propia.json()["has_voted"])
                self.assertNotContains(propia, str(voto.pk))
                self.error(cliente.get(f"/api/events/{self.evento.pk}/participation/", {"user_id": str(voto.cuenta_id)}), 400, "INVALID_REQUEST")
                self.error(cliente.get(f"/api/events/{self.evento.pk}/results/"), 403, "RESULTS_PRIVATE")
        editor = self.cliente_para("editor")
        for sufijo in ("", "add/", f"{voto.pk}/change/", f"{voto.pk}/delete/"):
            ruta = f"/admin/core/voto/{sufijo}"
            self.assertEqual(editor.get(ruta).status_code, 403)
            self.assertEqual(editor.post(ruta, {}, HTTP_X_CSRFTOKEN=token_csrf(editor)).status_code, 403)
        self.assertEqual(editor.get(reverse("admin:core_evento_conteos", args=[self.evento.pk])).status_code, 403)
        self.assertEqual(Voto.objects.count(), 1)

    def test_resultados_solo_se_publican_explicitamente_y_respetan_alcance_por_evento(self):
        self.assertEqual(self.votar(self.cliente_para()).status_code, 201)
        Cuenta.objects.filter(pk=self.cuentas["cliente"].pk).update(validado=True)
        HabilitacionVotoEvento.objects.create(cuenta=self.cuentas["cliente"], evento_id=str(self.evento.pk), esta_habilitada=True)
        self.assertEqual(self.votar(self.cliente_para("cliente"), proyecto=self.proyectos[1]).status_code, 201)
        anonimo = self.cliente_para(None)
        ruta = f"/api/events/{self.evento.pk}/results/"
        autorizado = self.cliente_para("resultados")
        self.assertEqual(autorizado.get(ruta).status_code, 200)
        self.error(autorizado.get(f"/api/events/{self.eventos[1].pk}/results/"), 403, "RESULTS_PRIVATE")
        admin = self.cliente_para("admin")
        self.guardar_evento(admin, cierre=timezone.now() - timedelta(minutes=1))
        self.error(anonimo.get(ruta), 401, "AUTH_REQUIRED")
        self.assertFalse(self.evento.resultados_publicados)
        self.guardar_evento(admin, publicar=True)
        respuesta = anonimo.get(ruta)
        self.assertEqual(respuesta.status_code, 200)
        filas = respuesta.json()["results"]
        self.assertEqual(len(filas), 2)
        self.assertEqual([(f["vote_count"], f["weighted_score"], f["rank"]) for f in filas], [(1, 1, 1), (1, 1, 1)])
        self.assertIn("no-store", respuesta["Cache-Control"])
        for cuenta in self.cuentas.values():
            self.assertNotContains(respuesta, str(cuenta.pk))
            self.assertNotContains(respuesta, cuenta.correo)
        for voto in Voto.objects.all():
            self.assertNotContains(respuesta, str(voto.pk))
            self.assertNotContains(respuesta, str(voto.clave_idempotencia))
        self.assertTrue(RegistroCambioEvento.objects.filter(evento=self.evento, cambios__has_key="resultados_publicados").exists())
        self.guardar_evento(admin, cierre=timezone.now() + timedelta(hours=1))
        self.error(anonimo.get(ruta), 401, "AUTH_REQUIRED")

    def test_contenido_publico_y_logs_de_rechazo_no_exponen_identidad_eleccion_o_clave(self):
        cliente = self.cliente_para()
        clave_intencion = uuid4()
        self.assertEqual(self.votar(cliente, clave_intencion).status_code, 201)
        voto = Voto.objects.get()
        anonimo = self.cliente_para(None)
        for ruta in ("/api/events/", f"/api/events/{self.evento.pk}/", f"/api/events/{self.evento.pk}/projects/", f"/api/events/{self.evento.pk}/projects/{self.proyectos[0].pk}/"):
            respuesta = anonimo.get(ruta)
            self.assertEqual(respuesta.status_code, 200)
            for secreto in (self.borrador.titulo, self.borrador.resumen, str(voto.pk), str(voto.cuenta_id), str(clave_intencion), self.clave, '"vote_count"', '"counts_by_type"'):
                self.assertNotContains(respuesta, secreto)
        editor = self.cliente_para("editor")
        with self.assertLogs("django", level=logging.WARNING) as captura:
            self.error(self.votar(cliente), 409, "ALREADY_VOTED")
            self.error(editor.get(f"/api/events/{self.evento.pk}/results/"), 403, "RESULTS_PRIVATE")
            self.error(self.votar(anonimo), 401, "AUTH_REQUIRED")
        logs = "\n".join(captura.output)
        for secreto in (str(voto.pk), str(voto.cuenta_id), str(clave_intencion), self.clave, self.cuentas["estudiante"].correo, cliente.session.session_key, self.borrador.titulo, self.proyectos[0].titulo, '"vote_count"', '"counts_by_type"'):
            self.assertNotIn(secreto, logs)


@tag("kan27", "postgresql")
@override_settings(**AJUSTES_ESTATICOS)
class PruebasConcurrenciaVotoKAN27(RecorridoVotacion, TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != "postgresql":
            raise RuntimeError("KAN-27 requiere PostgreSQL para validar transacciones de voto independientes")

    def setUp(self):
        crear_escenario(self)

    def simultaneas(self, claves, proyectos):
        barrera = Barrier(len(claves), timeout=20)

        def confirmar(indice):
            transaccion = {}

            def observar(ejecutar, sql, params, many, contexto):
                if '"core_cuenta"' in sql and "FOR NO KEY UPDATE" in sql and not transaccion:
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT pg_backend_pid(), txid_current()")
                        pid, xid = cursor.fetchone()
                    transaccion.update(pid=pid, xid=xid, atomica=connection.in_atomic_block)
                    barrera.wait()
                return ejecutar(sql, params, many, contexto)

            try:
                cliente = self.cliente_para()
                csrf = token_csrf(cliente)
                with connection.cursor() as cursor:
                    cursor.execute("SET statement_timeout = '10s'")
                with connection.execute_wrapper(observar):
                    respuesta = cliente.post(
                        f"/api/events/{self.evento.pk}/votes/",
                        {"project_id": str(proyectos[indice].pk)}, content_type="application/json",
                        HTTP_X_CSRFTOKEN=csrf, HTTP_IDEMPOTENCY_KEY=str(claves[indice]),
                    )
                return transaccion, respuesta.status_code, respuesta.json()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(claves)) as ejecutor:
            trabajos = [ejecutor.submit(confirmar, i) for i in range(len(claves))]
            resultados = [trabajo.result(timeout=40) for trabajo in trabajos]
        self.assertEqual(len({r[0]["pid"] for r in resultados}), len(claves))
        self.assertEqual(len({r[0]["xid"] for r in resultados}), len(claves))
        self.assertTrue(all(r[0]["atomica"] for r in resultados))
        self.assertEqual(Voto.objects.count(), 1)
        self.assertEqual(Voto.objects.get().cuenta_id, self.cuentas["estudiante"].pk)
        return resultados

    def test_intenciones_simultaneas_dejan_un_voto_con_login_csrf_y_transacciones_reales(self):
        resultados = self.simultaneas([uuid4() for _ in range(4)], self.proyectos * 2)
        self.assertEqual(sorted(r[1] for r in resultados), [201, 409, 409, 409])
        self.assertTrue(all(r[2]["error"]["code"] == "ALREADY_VOTED" for r in resultados if r[1] == 409))

    def test_reintentos_simultaneos_recuperan_el_mismo_recibo(self):
        resultados = self.simultaneas([uuid4()] * 4, [self.proyectos[0]] * 4)
        self.assertEqual(sorted(r[1] for r in resultados), [200, 200, 200, 201])
        self.assertTrue(all(r[2] == resultados[0][2] for r in resultados))

    def test_clave_compartida_con_cargas_distintas_no_cambia_el_voto(self):
        resultados = self.simultaneas([uuid4()] * 2, self.proyectos)
        self.assertEqual(sorted(r[1] for r in resultados), [201, 409])
        rechazo = next(r[2] for r in resultados if r[1] == 409)
        self.assertEqual(rechazo["error"]["code"], "IDEMPOTENCY_CONFLICT")
