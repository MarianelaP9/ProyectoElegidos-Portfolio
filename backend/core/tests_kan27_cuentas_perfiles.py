"""KAN-27: integración de gestión de cuentas, perfil y concurrencia académica."""

import json
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.contrib.auth.models import Permission
from django.db import connection, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings, tag
from django.urls import reverse
from django.utils import timezone

from .models import (
    AuditoriaCuenta, Carrera, Cuenta, Evento, HabilitacionVotoEvento,
    PerfilAcademico, PeriodoAcademico, Ramo, RegistroCorreccionPerfil,
    RegistroRecuperacionCuenta,
)
from .servicios_autenticacion import generar_credencial_temporal


def token_csrf(cliente):
    return cliente.get("/api/auth/csrf/").json()["csrf_token"]


def enviar_json(cliente, metodo, ruta, datos, **encabezados):
    return getattr(cliente, metodo)(
        ruta, datos, content_type="application/json", HTTP_X_CSRFTOKEN=token_csrf(cliente), **encabezados,
    )


@tag("kan27")
@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PruebasCuentasPerfilesKAN27(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.clave = secrets.token_urlsafe(30)
        cls.cuentas = {}
        for nombre, rol, staff in (
            ("estudiante", "student", False), ("otro", "student", False),
            ("cliente", "client", False), ("emprendedor", "entrepreneur", False),
            ("editor", "student", True), ("operador", "student", True),
        ):
            cls.cuentas[nombre] = Cuenta.objects.create_user(
                correo=f"kan27-perfil-{nombre}@example.invalid", password=cls.clave,
                nombre_visible=f"Prueba {nombre}", rol=rol, is_staff=staff,
            )
        cls.cuentas["operador"].user_permissions.set(Permission.objects.filter(
            content_type__app_label="core", codename__in=("change_cuenta", "change_perfilacademico"),
        ))
        cls.cuentas["editor"].user_permissions.set(Permission.objects.filter(
            content_type__app_label="core", codename__in=("view_proyecto", "change_proyecto"),
        ))
        cls.cuentas["admin"] = Cuenta.objects.create_superuser(
            correo="kan27-perfil-admin@example.invalid", password=cls.clave, nombre_visible="Prueba admin",
        )
        cls.periodo = PeriodoAcademico.objects.create(codigo="QA-K27", nombre="Período de prueba")
        cls.otro_periodo = PeriodoAcademico.objects.create(codigo="QA-K27-OTRO", nombre="Otro período")
        cls.carrera = Carrera.objects.create(codigo="QA-K27-A", nombre="Carrera de prueba")
        cls.otra_carrera = Carrera.objects.create(codigo="QA-K27-B", nombre="Otra carrera")
        cls.ramo = Ramo.objects.create(carrera=cls.carrera, periodo_academico=cls.periodo, codigo="A", nombre="Ramo A")
        cls.otro_ramo = Ramo.objects.create(carrera=cls.carrera, periodo_academico=cls.periodo, codigo="B", nombre="Ramo B")
        cls.ramo_ajeno = Ramo.objects.create(carrera=cls.otra_carrera, periodo_academico=cls.periodo, codigo="C", nombre="Ramo C")
        cls.ramo_otro_periodo = Ramo.objects.create(carrera=cls.carrera, periodo_academico=cls.otro_periodo, codigo="D", nombre="Ramo D")
        ahora = timezone.now()
        cls.evento = Evento.objects.create(
            periodo_academico=cls.periodo, titulo="Evento ficticio", descripcion="Prueba",
            estado_publicacion="published", votacion_abre=ahora - timedelta(hours=1),
            votacion_cierra=ahora + timedelta(hours=1),
        )

    def cliente_para(self, nombre="estudiante", clave=None):
        cliente = Client(enforce_csrf_checks=True)
        if nombre:
            respuesta = enviar_json(cliente, "post", "/api/auth/login/", {
                "login": self.cuentas[nombre].correo, "password": clave or self.clave,
            })
            self.assertEqual(respuesta.status_code, 200)
        return cliente

    def ruta_perfil(self):
        return f"/api/me/academic-profiles/{self.periodo.pk}/"

    def seleccion(self, ramo=None, carrera=None):
        return {"career_id": str((carrera or self.carrera).pk), "course_id": str((ramo or self.ramo).pk)}

    def confirmar(self, cliente=None):
        respuesta = enviar_json(cliente or self.cliente_para(), "put", self.ruta_perfil(), self.seleccion())
        self.assertEqual(respuesta.status_code, 200)
        return PerfilAcademico.objects.get(cuenta=self.cuentas["estudiante"], periodo_academico=self.periodo)

    def habilitacion(self, cuenta=None, habilitada=False):
        Cuenta.objects.filter(pk=(cuenta or self.cuentas["estudiante"]).pk).update(validado=habilitada)
        return HabilitacionVotoEvento.objects.create(
            cuenta=cuenta or self.cuentas["estudiante"], evento_id=str(self.evento.pk), esta_habilitada=habilitada,
        )

    def datos_cuenta(self, cuenta, **extras):
        fecha = timezone.localtime(cuenta.fecha_registro)
        return {
            "correo": cuenta.correo, "nombre_visible": "Nombre revisado de prueba", "rol": cuenta.rol,
            "fecha_registro_0": fecha.strftime("%Y-%m-%d"), "fecha_registro_1": fecha.strftime("%H:%M:%S"),
        } | extras

    def test_operador_no_puede_elevarse_a_superusuario_desde_el_formulario(self):
        cliente = self.cliente_para("operador")
        cuenta = self.cuentas["operador"]
        ruta = reverse("admin:core_cuenta_change", args=[cuenta.pk])
        respuesta = cliente.post(ruta, self.datos_cuenta(cuenta, is_superuser="on"), HTTP_X_CSRFTOKEN=token_csrf(cliente))
        self.assertEqual(respuesta.status_code, 302)
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.nombre_visible, "Nombre revisado de prueba")
        self.assertFalse(cuenta.is_superuser)

    def test_cambio_de_rol_administrativo_no_reinicia_perfil_ni_habilitacion(self):
        perfil = self.confirmar()
        habilitacion = self.habilitacion()
        antes = (PerfilAcademico.objects.values().get(pk=perfil.pk), HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk))
        cuenta = self.cuentas["estudiante"]
        cliente = self.cliente_para()
        operador = self.cliente_para("operador")
        ruta = reverse("admin:core_cuenta_change", args=[cuenta.pk])
        for rol in ("client", "student"):
            respuesta = operador.post(ruta, self.datos_cuenta(cuenta, rol=rol), HTTP_X_CSRFTOKEN=token_csrf(operador))
            self.assertEqual(respuesta.status_code, 302)
            self.assertEqual(cliente.get("/api/me/").json()["role"], rol)
            self.assertEqual(antes, (PerfilAcademico.objects.values().get(pk=perfil.pk), HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk)))
        self.assertEqual(cliente.get(self.ruta_perfil()).json()["profile_status"], "confirmed")
        self.assertEqual(Cuenta.objects.filter(pk=cuenta.pk).count(), 1)

    def test_catalogo_y_perfil_exigen_sesion_y_no_escriben_al_consultar(self):
        cliente = self.cliente_para(None)
        for ruta in ("/api/careers/", "/api/courses/", self.ruta_perfil(), self.ruta_perfil() + "status/", f"/api/events/{self.evento.pk}/eligibility/"):
            with self.subTest(ruta=ruta):
                respuesta = cliente.get(ruta)
                self.assertEqual((respuesta.status_code, respuesta.json()["error"]["code"]), (401, "AUTH_REQUIRED"))
        cliente = self.cliente_para()
        self.assertEqual(cliente.get(self.ruta_perfil()).json()["profile_status"], "pending")
        self.assertFalse(PerfilAcademico.objects.exists())

    def test_confirmacion_y_reintento_conservan_perfil_al_reingresar(self):
        cliente = self.cliente_para()
        perfil = self.confirmar(cliente)
        antes = PerfilAcademico.objects.values().get(pk=perfil.pk)
        self.confirmar(cliente)
        self.assertEqual(PerfilAcademico.objects.values().get(pk=perfil.pk), antes)
        enviar_json(cliente, "post", "/api/auth/logout/", {})
        respuesta = self.cliente_para().get(self.ruta_perfil())
        self.assertEqual(respuesta.json()["course_id"], str(self.ramo.pk))
        self.assertFalse(respuesta.json()["editable"])
        self.assertIn("no-store", respuesta["Cache-Control"])
        self.assertEqual(PerfilAcademico.objects.count(), 1)

    def test_seleccion_confirmada_no_se_cambia_ni_borra_por_api(self):
        cliente = self.cliente_para()
        perfil = self.confirmar(cliente)
        antes = PerfilAcademico.objects.values().get(pk=perfil.pk)
        cambio = enviar_json(cliente, "put", self.ruta_perfil(), self.seleccion(self.otro_ramo))
        self.assertEqual((cambio.status_code, cambio.json()["error"]["code"]), (409, "PROFILE_LOCKED"))
        vacio = enviar_json(cliente, "put", self.ruta_perfil(), {})
        self.assertEqual(vacio.status_code, 400)
        borrado = enviar_json(cliente, "delete", self.ruta_perfil(), {})
        self.assertEqual(borrado.status_code, 405)
        self.assertEqual(PerfilAcademico.objects.values().get(pk=perfil.pk), antes)

    def test_seleccion_exige_csrf_y_rechaza_suplantar_otra_cuenta(self):
        cliente = self.cliente_para()
        self.assertEqual(cliente.put(self.ruta_perfil(), self.seleccion(), content_type="application/json").status_code, 403)
        datos = self.seleccion() | {"user_id": str(self.cuentas["otro"].pk)}
        self.assertEqual(enviar_json(cliente, "put", self.ruta_perfil(), datos).status_code, 400)
        self.assertFalse(PerfilAcademico.objects.exists())
        self.confirmar(cliente)
        otro = self.cliente_para("otro")
        respuesta = otro.get(self.ruta_perfil(), {"user_id": str(self.cuentas["estudiante"].pk)})
        self.assertIsNone(respuesta.json()["course_id"])
        self.assertEqual(respuesta.json()["profile_status"], "pending")

    def test_relaciones_invalidas_o_inactivas_no_crean_perfil(self):
        cliente = self.cliente_para()
        for ramo in (self.ramo_ajeno, self.ramo_otro_periodo):
            with self.subTest(ramo=ramo.codigo):
                respuesta = enviar_json(cliente, "put", self.ruta_perfil(), self.seleccion(ramo))
                self.assertEqual((respuesta.status_code, respuesta.json()["error"]["code"]), (422, "ACADEMIC_SELECTION_INVALID"))
        for modelo, instancia, campo in ((Ramo, self.ramo, "esta_activo"), (Carrera, self.carrera, "esta_activa")):
            modelo.objects.filter(pk=instancia.pk).update(**{campo: False})
            self.assertEqual(enviar_json(cliente, "put", self.ruta_perfil(), self.seleccion()).status_code, 422)
            modelo.objects.filter(pk=instancia.pk).update(**{campo: True})
        self.assertFalse(PerfilAcademico.objects.exists())

    def test_externos_no_requieren_perfil_y_no_pueden_crearlo(self):
        for nombre in ("cliente", "emprendedor"):
            with self.subTest(rol=nombre):
                cliente = self.cliente_para(nombre)
                estado = cliente.get(self.ruta_perfil() + "status/").json()
                self.assertEqual(estado["profile_status"], "not_required")
                self.assertFalse(estado["requires_academic_profile"])
                for respuesta in (cliente.get(self.ruta_perfil()), enviar_json(cliente, "put", self.ruta_perfil(), self.seleccion())):
                    self.assertEqual((respuesta.status_code, respuesta.json()["error"]["code"]), (403, "PROFILE_NOT_APPLICABLE"))
        self.assertFalse(PerfilAcademico.objects.exists())

    def test_catalogo_filtra_relacion_periodo_y_estados_sin_datos_de_cuentas(self):
        Ramo.objects.filter(pk=self.otro_ramo.pk).update(esta_activo=False)
        Carrera.objects.filter(pk=self.otra_carrera.pk).update(esta_activa=False)
        cliente = self.cliente_para()
        carreras = cliente.get("/api/careers/")
        self.assertEqual(carreras.json()["count"], 1)
        ramos = cliente.get("/api/courses/", {"career_id": str(self.carrera.pk), "academic_term_id": str(self.periodo.pk)})
        self.assertEqual(ramos.status_code, 200)
        self.assertEqual([r["course_id"] for r in ramos.json()["results"]], [str(self.ramo.pk)])
        for respuesta in (carreras, ramos):
            for cuenta in self.cuentas.values():
                for dato in (str(cuenta.pk), cuenta.correo, cuenta.password):
                    self.assertNotContains(respuesta, dato)

    def test_admin_y_externos_sin_habilitacion_reciben_not_enabled(self):
        for nombre in ("estudiante", "cliente", "emprendedor", "editor", "operador", "admin"):
            with self.subTest(rol=nombre):
                respuesta = self.cliente_para(nombre).get(f"/api/events/{self.evento.pk}/eligibility/")
                self.assertEqual(respuesta.status_code, 200)
                datos = respuesta.json()
                self.assertFalse(datos["is_enabled"])
                self.assertFalse(datos["can_vote"])
                self.assertIn("NOT_ENABLED", datos["reason_codes"])
        self.assertFalse(HabilitacionVotoEvento.objects.exists())

    def test_ventana_y_publicacion_restringen_la_evaluacion_de_habilitacion(self):
        self.habilitacion(self.cuentas["cliente"], True)
        cliente = self.cliente_para("cliente")
        ruta = f"/api/events/{self.evento.pk}/eligibility/"
        self.assertEqual(cliente.get(ruta).json()["reason_codes"], [])
        ahora = timezone.now()
        for abre, cierra in ((ahora + timedelta(hours=1), ahora + timedelta(hours=2)), (ahora - timedelta(hours=2), ahora - timedelta(hours=1))):
            Evento.objects.filter(pk=self.evento.pk).update(votacion_abre=abre, votacion_cierra=cierra)
            datos = cliente.get(ruta).json()
            self.assertFalse(datos["can_vote"])
            self.assertIn("EVENT_CLOSED", datos["reason_codes"])
        for estado in ("draft", "hidden"):
            Evento.objects.filter(pk=self.evento.pk).update(estado_publicacion=estado)
            self.assertEqual(cliente.get(ruta).status_code, 404)

    def test_editor_no_accede_a_recuperacion_correccion_ni_nuevas_auditorias(self):
        perfil = self.confirmar()
        cliente = self.cliente_para("editor")
        rutas = (
            reverse("admin:core_cuenta_recuperar", args=[self.cuentas["estudiante"].pk]),
            reverse("admin:core_perfilacademico_corregir", args=[perfil.pk]),
        )
        for ruta in rutas:
            self.assertEqual(cliente.get(ruta).status_code, 403)
            self.assertEqual(cliente.post(ruta, {"motivo": "Intento ajeno"}, HTTP_X_CSRFTOKEN=token_csrf(cliente)).status_code, 403)
        for modelo in ("auditoriacuenta", "registrocorreccionperfil"):
            self.assertEqual(cliente.get(reverse(f"admin:core_{modelo}_changelist")).status_code, 403)
        self.assertFalse(AuditoriaCuenta.objects.exists())
        self.assertFalse(RegistroCorreccionPerfil.objects.exists())

    def test_correccion_admin_exige_motivo_y_preserva_identidad_habilitacion_y_bloqueo(self):
        perfil = self.confirmar()
        habilitacion = self.habilitacion()
        antes = HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk)
        cliente = self.cliente_para("operador")
        ruta = reverse("admin:core_perfilacademico_corregir", args=[perfil.pk])
        datos = {"carrera": str(self.carrera.pk), "ramo": str(self.otro_ramo.pk), "motivo": "Corrección ficticia verificada"}
        self.assertEqual(cliente.post(ruta, datos).status_code, 403)
        for motivo in ("", "   "):
            self.assertEqual(cliente.post(ruta, datos | {"motivo": motivo}, HTTP_X_CSRFTOKEN=token_csrf(cliente)).status_code, 200)
        self.assertFalse(RegistroCorreccionPerfil.objects.exists())
        respuesta = cliente.post(ruta, datos, HTTP_X_CSRFTOKEN=token_csrf(cliente))
        self.assertEqual(respuesta.status_code, 302)
        perfil.refresh_from_db()
        self.assertEqual(perfil.cuenta_id, self.cuentas["estudiante"].pk)
        self.assertEqual(perfil.ramo_id, self.otro_ramo.pk)
        self.assertFalse(perfil.editable)
        registro = RegistroCorreccionPerfil.objects.get(perfil=perfil)
        self.assertEqual((registro.actor_id, registro.ramo_anterior_id, registro.ramo_nuevo_id), (self.cuentas["operador"].pk, self.ramo.pk, self.otro_ramo.pk))
        self.assertEqual(HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk), antes)
        self.assertEqual(PerfilAcademico.objects.count(), 1)
        repetido = enviar_json(self.cliente_para(), "put", self.ruta_perfil(), self.seleccion())
        self.assertEqual(repetido.status_code, 409)

    def test_recuperacion_admin_revoca_sesiones_y_entrega_temporal_sin_publicarla_en_auditoria(self):
        perfil = self.confirmar()
        habilitacion = self.habilitacion()
        antes = (PerfilAcademico.objects.values().get(pk=perfil.pk), HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk))
        sesiones = [self.cliente_para(), self.cliente_para()]
        cliente = self.cliente_para("operador")
        ruta = reverse("admin:core_cuenta_recuperar", args=[self.cuentas["estudiante"].pk])
        datos = {"motivo": "Recuperación ficticia verificada", "identidad_verificada": "on"}
        self.assertEqual(cliente.post(ruta, datos).status_code, 403)
        self.assertEqual(cliente.post(ruta, {"motivo": datos["motivo"]}, HTTP_X_CSRFTOKEN=token_csrf(cliente)).status_code, 200)
        self.assertFalse(RegistroRecuperacionCuenta.objects.exists())
        respuesta = cliente.post(ruta, datos, HTTP_X_CSRFTOKEN=token_csrf(cliente), follow=True)
        self.assertEqual(respuesta.status_code, 200)
        aviso = " ".join(str(mensaje) for mensaje in respuesta.context["messages"])
        coincidencia = re.search(r"Credencial temporal: ([A-Za-z0-9_-]+)", aviso)
        self.assertIsNotNone(coincidencia)
        temporal = coincidencia.group(1)
        cuenta = Cuenta.objects.get(pk=self.cuentas["estudiante"].pk)
        self.assertTrue(cuenta.check_password(temporal))
        self.assertTrue(cuenta.requiere_cambio_clave)
        self.assertGreater(cuenta.credencial_temporal_expira_en, timezone.now())
        self.assertNotContains(cliente.get(reverse("admin:core_cuenta_change", args=[cuenta.pk])), temporal)
        for sesion in sesiones:
            self.assertEqual(sesion.get("/api/me/").status_code, 401)
        self.assertEqual(antes, (PerfilAcademico.objects.values().get(pk=perfil.pk), HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk)))
        registro = RegistroRecuperacionCuenta.objects.get()
        self.assertEqual((registro.cuenta_id, registro.actor_id), (cuenta.pk, self.cuentas["operador"].pk))
        auditoria = json.dumps(list(AuditoriaCuenta.objects.values()), default=str)
        for secreto in (temporal, self.clave, cuenta.password):
            self.assertNotIn(secreto, auditoria)
        self.assertEqual(AuditoriaCuenta.objects.get().operacion, "acceso_recuperado")

    def test_correccion_invalida_no_modifica_perfil_ni_crea_auditoria(self):
        perfil = self.confirmar()
        antes = PerfilAcademico.objects.values().get(pk=perfil.pk)
        cliente = self.cliente_para("operador")
        ruta = reverse("admin:core_perfilacademico_corregir", args=[perfil.pk])
        for ramo in (self.ramo_ajeno, self.ramo_otro_periodo):
            respuesta = cliente.post(ruta, {"carrera": str(self.carrera.pk), "ramo": str(ramo.pk), "motivo": "Revisión ficticia"}, HTTP_X_CSRFTOKEN=token_csrf(cliente))
            self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(PerfilAcademico.objects.values().get(pk=perfil.pk), antes)
        self.assertFalse(RegistroCorreccionPerfil.objects.exists())

    def test_recuperar_cuenta_inactiva_no_la_reactiva_ni_habilita_para_evento(self):
        cuenta = self.cuentas["estudiante"]
        Cuenta.objects.filter(pk=cuenta.pk).update(is_active=False)
        habilitacion = self.habilitacion()
        cliente = self.cliente_para("operador")
        ruta = reverse("admin:core_cuenta_recuperar", args=[cuenta.pk])
        respuesta = cliente.post(ruta, {"motivo": "Recuperación ficticia", "identidad_verificada": "on"}, HTTP_X_CSRFTOKEN=token_csrf(cliente))
        self.assertEqual(respuesta.status_code, 302)
        cuenta.refresh_from_db()
        habilitacion.refresh_from_db()
        self.assertFalse(cuenta.is_active)
        self.assertFalse(habilitacion.esta_habilitada)
        self.assertTrue(cuenta.requiere_cambio_clave)

    def test_temporal_expirada_no_inicia_sesion(self):
        cuenta = self.cuentas["estudiante"]
        temporal, _ = generar_credencial_temporal(cuenta=cuenta, actor=self.cuentas["operador"], motivo="Prueba de expiración")
        Cuenta.objects.filter(pk=cuenta.pk).update(credencial_temporal_expira_en=timezone.now() - timedelta(seconds=1))
        cliente = self.cliente_para(None)
        respuesta = enviar_json(cliente, "post", "/api/auth/login/", {"login": cuenta.correo, "password": temporal})
        self.assertEqual((respuesta.status_code, respuesta.json()["error"]["code"]), (401, "INVALID_CREDENTIALS"))
        self.assertEqual(cliente.get("/api/auth/session/").json()["session_status"], "anonymous")

    def test_cambio_de_clave_exige_csrf_y_clave_actual_y_conserva_perfil(self):
        perfil = self.confirmar()
        habilitacion = self.habilitacion()
        antes = (PerfilAcademico.objects.values().get(pk=perfil.pk), HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk))
        cuenta = self.cuentas["estudiante"]
        temporal, _ = generar_credencial_temporal(cuenta=cuenta, actor=self.cuentas["operador"], motivo="Cambio de prueba")
        cliente = self.cliente_para(clave=temporal)
        otra_sesion = self.cliente_para(clave=temporal)
        nueva = secrets.token_urlsafe(32)
        ruta = "/api/auth/change-password/"
        datos = {"current_password": temporal, "new_password": nueva}
        self.assertEqual(cliente.post(ruta, datos, content_type="application/json").status_code, 403)
        self.assertEqual(enviar_json(cliente, "post", ruta, datos | {"current_password": secrets.token_urlsafe(32)}).status_code, 401)
        self.assertEqual(enviar_json(cliente, "post", ruta, datos | {"new_password": "x"}).status_code, 400)
        cuenta.refresh_from_db()
        self.assertTrue(cuenta.check_password(temporal))
        respuesta = enviar_json(cliente, "post", ruta, datos)
        self.assertEqual((respuesta.status_code, respuesta.json()), (200, {"changed": True}))
        cuenta.refresh_from_db()
        self.assertTrue(cuenta.check_password(nueva))
        self.assertFalse(cuenta.requiere_cambio_clave)
        self.assertIsNone(cuenta.credencial_temporal_expira_en)
        self.assertEqual(cliente.get("/api/me/").status_code, 200)
        self.assertEqual(otra_sesion.get("/api/me/").status_code, 401)
        self.assertEqual(antes, (PerfilAcademico.objects.values().get(pk=perfil.pk), HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk)))
        self.assertEqual(self.cliente_para(clave=nueva).get("/api/me/").json()["user_id"], str(cuenta.pk))

    def test_deshabilitar_y_rehabilitar_por_admin_no_concede_habilitacion_de_evento(self):
        perfil = self.confirmar()
        habilitacion = self.habilitacion()
        sesion = self.cliente_para()
        operador = self.cliente_para("operador")
        cuenta = self.cuentas["estudiante"]
        ruta = reverse("admin:core_cuenta_changelist")
        for accion in ("deshabilitar", "habilitar"):
            respuesta = operador.post(ruta, {"action": accion, "_selected_action": str(cuenta.pk)}, HTTP_X_CSRFTOKEN=token_csrf(operador))
            self.assertEqual(respuesta.status_code, 302)
            if accion == "deshabilitar":
                self.assertEqual(sesion.get("/api/me/").status_code, 401)
        cuenta.refresh_from_db()
        habilitacion.refresh_from_db()
        self.assertTrue(cuenta.is_active)
        self.assertFalse(habilitacion.esta_habilitada)
        self.assertTrue(PerfilAcademico.objects.filter(pk=perfil.pk).exists())
        self.assertEqual(set(AuditoriaCuenta.objects.values_list("operacion", flat=True)), {"cuenta_deshabilitada", "cuenta_habilitada"})


@tag("kan27", "postgresql")
class PruebasConcurrenciaPerfilKAN27(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if connection.vendor != "postgresql":
            raise RuntimeError("KAN-27 requiere PostgreSQL para comprobar concurrencia real")

    def setUp(self):
        self.clave = secrets.token_urlsafe(30)
        self.cuenta = Cuenta.objects.create_user(correo="kan27-concurrencia@example.invalid", password=self.clave)
        self.periodo = PeriodoAcademico.objects.create(codigo="QA-PG", nombre="Período de concurrencia")
        self.carrera = Carrera.objects.create(codigo="QA-PG", nombre="Carrera de prueba")
        self.ramos = [Ramo.objects.create(carrera=self.carrera, periodo_academico=self.periodo, codigo=str(i), nombre=f"Ramo {i}") for i in range(2)]

    def ejecutar_simultaneas(self, ramos):
        barrera = Barrier(2, timeout=15)

        def seleccionar(ramo_id):
            try:
                cliente = Client(enforce_csrf_checks=True)
                login = enviar_json(cliente, "post", "/api/auth/login/", {"login": self.cuenta.correo, "password": self.clave})
                self.assertEqual(login.status_code, 200)
                csrf = token_csrf(cliente)
                with connection.cursor() as cursor:
                    cursor.execute("SET statement_timeout = '10s'")
                    cursor.execute("SELECT pg_backend_pid()")
                    pid = cursor.fetchone()[0]
                self.assertTrue(connection.get_autocommit())
                barrera.wait()
                respuesta = cliente.put(
                    f"/api/me/academic-profiles/{self.periodo.pk}/",
                    {"career_id": str(self.carrera.pk), "course_id": str(ramo_id)},
                    content_type="application/json", HTTP_X_CSRFTOKEN=csrf,
                )
                return pid, respuesta.status_code, respuesta.json()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as ejecutor:
            trabajos = [ejecutor.submit(seleccionar, ramo.pk) for ramo in ramos]
            resultados = [trabajo.result(timeout=25) for trabajo in trabajos]
        self.assertEqual(len({r[0] for r in resultados}), 2, "Las solicitudes deben usar conexiones PostgreSQL diferentes")
        self.assertEqual(PerfilAcademico.objects.filter(cuenta=self.cuenta, periodo_academico=self.periodo).count(), 1)
        return resultados

    def test_dos_selecciones_iguales_son_idempotentes_con_conexiones_independientes(self):
        resultados = self.ejecutar_simultaneas([self.ramos[0], self.ramos[0]])
        self.assertEqual([r[1] for r in resultados], [200, 200])
        self.assertEqual(resultados[0][2], resultados[1][2])

    def test_dos_ramos_distintos_no_sobrescriben_el_perfil_confirmado(self):
        resultados = self.ejecutar_simultaneas(self.ramos)
        self.assertEqual(sorted(r[1] for r in resultados), [200, 409])
        ganador = next(r[2] for r in resultados if r[1] == 200)
        rechazo = next(r[2] for r in resultados if r[1] == 409)
        self.assertEqual(rechazo["error"]["code"], "PROFILE_LOCKED")
        self.assertEqual(str(PerfilAcademico.objects.get().ramo_id), ganador["course_id"])
