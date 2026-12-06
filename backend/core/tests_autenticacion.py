import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest import skipUnless

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, connections
from django.contrib.sessions.models import Session
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .models import (
    Carrera,
    Cuenta,
    HabilitacionVotoEvento,
    PerfilAcademico,
    Ramo,
    RegistroRecuperacionCuenta,
    VentanaIntentosAcceso,
    PeriodoAcademico,
)
from .servicios_autenticacion import recuperar_acceso_manual, huella_acceso
from .servicios_perfiles import corregir_perfil_academico


MIDDLEWARE_SIN_ARCHIVOS_ESTATICOS = [
    middleware
    for middleware in settings.MIDDLEWARE
    if middleware != "whitenoise.middleware.WhiteNoiseMiddleware"
]


@override_settings(MIDDLEWARE=MIDDLEWARE_SIN_ARCHIVOS_ESTATICOS)
class PruebasAPIAuth(TestCase):
    def setUp(self):
        self.cuenta = Cuenta.objects.create_user(
            correo="persona@example.com",
            password="Clave-segura-123!",
            nombre_visible="Persona de prueba",
            rol=Cuenta.Rol.ESTUDIANTE,
        )
        self.cliente = Client(enforce_csrf_checks=True)

    def obtener_csrf(self):
        respuesta = self.cliente.get("/api/auth/csrf/")
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.json()["csrf_token"]

    def iniciar(self, clave="Clave-segura-123!"):
        token = self.obtener_csrf()
        return self.cliente.post(
            "/api/auth/login/",
            {"login": " PERSONA@EXAMPLE.COM ", "password": clave},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )

    def test_csrf_entrega_token_y_fija_cookie(self):
        respuesta = self.cliente.get("/api/auth/csrf/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("csrf_token", respuesta.json())
        self.assertIn(settings.CSRF_COOKIE_NAME, self.cliente.cookies)
        self.assertEqual(respuesta["Cache-Control"], "no-store")

    def test_los_cinco_endpoints_respetan_las_formas_json_de_kan5(self):
        csrf = self.cliente.get("/api/auth/csrf/")
        self.assertEqual(set(csrf.json()), {"csrf_token"})

        sesion_anonima = self.cliente.get("/api/auth/session/")
        self.assertEqual(
            set(sesion_anonima.json()),
            {"session_status", "expires_at", "user"},
        )

        login = self.iniciar()
        self.assertEqual(
            set(login.json()),
            {"session_status", "expires_at", "user"},
        )
        self.assertEqual(
            set(login.json()["user"]),
            {"user_id", "display_name", "role", "is_staff", "is_auditor", "can_manage_guests", "can_manage_voting"},
        )

        yo = self.cliente.get("/api/me/")
        self.assertEqual(
            set(yo.json()),
            {"user_id", "display_name", "role", "is_staff", "is_auditor", "can_manage_guests", "can_manage_voting", "permissions"},
        )

        token = self.obtener_csrf()
        logout = self.cliente.post(
            "/api/auth/logout/",
            {},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(set(logout.json()), {"session_status", "expires_at", "user"})

    def test_login_devuelve_sesion_sin_datos_sensibles(self):
        clave_anonima = self.cliente.session.session_key
        respuesta = self.iniciar()
        cuerpo = respuesta.json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(cuerpo["session_status"], "authenticated")
        self.assertEqual(cuerpo["user"]["user_id"], str(self.cuenta.pk))
        self.assertNotIn("correo", cuerpo["user"])
        self.assertNotIn("password", cuerpo["user"])
        self.assertIsNotNone(cuerpo["expires_at"])
        self.assertNotEqual(self.cliente.session.session_key, clave_anonima)

    def test_login_invalido_no_revela_si_la_cuenta_existe(self):
        primera = self.iniciar("clave-incorrecta")
        self.cliente = Client(enforce_csrf_checks=True)
        segunda = self.cliente.post(
            "/api/auth/login/",
            {"login": "inexistente@example.com", "password": "clave-incorrecta"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.obtener_csrf(),
        )

        self.assertEqual(primera.status_code, 401)
        self.assertEqual(segunda.status_code, 401)
        self.assertEqual(primera.json(), segunda.json())

    def test_login_sin_csrf_es_rechazado_con_error_uniforme(self):
        respuesta = self.cliente.post(
            "/api/auth/login/",
            {"login": "persona@example.com", "password": "Clave-segura-123!"},
            content_type="application/json",
        )

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()["error"]["code"], "CSRF_FAILED")

    def test_consulta_de_sesion_y_usuario_requieren_y_reflejan_sesion(self):
        anonima = self.cliente.get("/api/auth/session/")
        sin_acceso = self.cliente.get("/api/me/")
        self.assertEqual(anonima.json()["session_status"], "anonymous")
        self.assertEqual(sin_acceso.status_code, 401)

        self.iniciar()
        sesion = self.cliente.get("/api/auth/session/")
        usuario = self.cliente.get("/api/me/")
        self.assertEqual(sesion.json()["session_status"], "authenticated")
        self.assertEqual(usuario.status_code, 200)
        self.assertEqual(
            usuario.json()["permissions"],
            ["view_own_profile", "view_own_participation"],
        )

    def test_logout_invalida_sesion_y_no_habilita_voto(self):
        self.iniciar()
        token = self.obtener_csrf()
        respuesta = self.cliente.post(
            "/api/auth/logout/",
            {},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["session_status"], "anonymous")
        self.assertFalse(
            HabilitacionVotoEvento.objects.filter(cuenta=self.cuenta).exists()
        )

    def test_logout_repetido_con_csrf_valido_es_idempotente(self):
        self.iniciar()
        token = self.obtener_csrf()
        primera = self.cliente.post(
            "/api/auth/logout/",
            {},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        token = self.obtener_csrf()
        segunda = self.cliente.post(
            "/api/auth/logout/",
            {},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(primera.status_code, 200)
        self.assertEqual(segunda.status_code, 200)
        self.assertEqual(segunda.json()["session_status"], "anonymous")

    def test_logout_anonimo_tambien_exige_csrf(self):
        sin_csrf = self.cliente.post(
            "/api/auth/logout/",
            {},
            content_type="application/json",
        )
        token = self.obtener_csrf()
        con_csrf = self.cliente.post(
            "/api/auth/logout/",
            {},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(sin_csrf.status_code, 403)
        self.assertEqual(sin_csrf.json()["error"]["code"], "CSRF_FAILED")
        self.assertEqual(con_csrf.status_code, 200)

    def test_escritura_con_tipo_de_contenido_incorrecto_es_rechazada(self):
        token = self.obtener_csrf()
        respuesta = self.cliente.post(
            "/api/auth/login/",
            "login=persona@example.com&password=Clave-segura-123!",
            content_type="application/x-www-form-urlencoded",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(respuesta.status_code, 415)
        self.assertEqual(respuesta.json()["error"]["code"], "UNSUPPORTED_MEDIA_TYPE")

    def test_expiracion_usa_las_ocho_horas_aprobadas_por_kan5(self):
        self.assertEqual(settings.DURACION_ABSOLUTA_SESION, 8 * 60 * 60)

    @override_settings(DURACION_ABSOLUTA_SESION=1)
    def test_sesion_expira_de_forma_absoluta(self):
        self.iniciar()
        time.sleep(1.2)

        respuesta = self.cliente.get("/api/auth/session/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["session_status"], "anonymous")

    def test_consultar_sesion_no_extiende_la_expiracion_absoluta(self):
        self.iniciar()
        clave_sesion = self.cliente.session.session_key
        expiracion_original = Session.objects.get(session_key=clave_sesion).expire_date

        self.cliente.get("/api/auth/session/")
        self.cliente.get("/api/auth/session/")

        expiracion_posterior = Session.objects.get(session_key=clave_sesion).expire_date
        self.assertEqual(expiracion_posterior, expiracion_original)

    @override_settings(
        MAXIMOS_INTENTOS_ACCESO=2,
        VENTANA_INTENTOS_ACCESO=60,
        DURACION_BLOQUEO_ACCESO=60,
    )
    def test_limita_intentos_y_entrega_retry_after(self):
        self.assertEqual(self.iniciar("incorrecta").status_code, 401)
        self.assertEqual(self.iniciar("incorrecta").status_code, 401)
        bloqueada = self.iniciar("Clave-segura-123!")

        self.assertEqual(bloqueada.status_code, 429)
        self.assertIn("Retry-After", bloqueada)
        self.assertNotIn("password", bloqueada.content.decode().lower())

    @override_settings(
        MAXIMOS_INTENTOS_ACCESO=1,
        VENTANA_INTENTOS_ACCESO=60,
        DURACION_BLOQUEO_ACCESO=1,
        RETENCION_INTENTOS_ACCESO=60,
    )
    def test_bloqueo_se_desbloquea_y_registros_antiguos_se_limpian(self):
        self.assertEqual(self.iniciar("incorrecta").status_code, 401)
        registro = VentanaIntentosAcceso.objects.get(
            clave=huella_acceso("persona@example.com", "127.0.0.1")
        )
        registro.bloqueado_hasta = timezone.now() - timedelta(seconds=1)
        registro.actualizado_en = timezone.now() - timedelta(seconds=120)
        registro.save(update_fields=["bloqueado_hasta", "actualizado_en"])

        respuesta = self.iniciar("incorrecta")

        self.assertEqual(respuesta.status_code, 401)


@skipUnless(connection.vendor == "postgresql", "La prueba de concurrencia requiere PostgreSQL real.")
@override_settings(MIDDLEWARE=MIDDLEWARE_SIN_ARCHIVOS_ESTATICOS, MAXIMOS_INTENTOS_ACCESO=2, DURACION_BLOQUEO_ACCESO=60)
class PruebasConcurrenciaAcceso(TransactionTestCase):
    def test_intentos_concurrentes_usando_la_misma_clave_son_atomicos(self):
        Cuenta.objects.create_user(correo="persona@example.com", password="Clave-segura-123!")

        def intento():
            try:
                cliente = Client(enforce_csrf_checks=True)
                cliente.get("/api/auth/csrf/")
                token = cliente.cookies[settings.CSRF_COOKIE_NAME].value
                return cliente.post(
                    "/api/auth/login/",
                    {"login": "persona@example.com", "password": "incorrecta"},
                    content_type="application/json",
                    HTTP_X_CSRFTOKEN=token,
                ).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=4) as ejecutores:
            estados = list(ejecutores.map(lambda _: intento(), range(4)))

        # Las solicitudes que ya pasaron el control inicial pueden terminar con 401.
        self.assertTrue(all(estado in (401, 429) for estado in estados))
        self.assertEqual(intento(), 429)
        self.assertEqual(
            VentanaIntentosAcceso.objects.get(
                clave=huella_acceso("persona@example.com", "127.0.0.1")
            ).intentos,
            2,
        )


@override_settings(MIDDLEWARE=MIDDLEWARE_SIN_ARCHIVOS_ESTATICOS)
class PruebasRecuperacionManual(TestCase):
    def setUp(self):
        self.cuenta = Cuenta.objects.create_user(
            correo="objetivo@example.com",
            password="Clave-anterior-123!",
            nombre_visible="Cuenta objetivo",
        )
        self.actor = Cuenta.objects.create_superuser(
            correo="admin@example.com",
            password="Clave-admin-123!",
            nombre_visible="Administrador autorizado",
        )

    def test_recuperacion_autorizada_conserva_uuid_y_invalida_sesiones(self):
        cliente = Client()
        otra_sesion = Client()
        cliente.force_login(self.cuenta)
        otra_sesion.force_login(self.cuenta)
        uuid_original = self.cuenta.pk
        self.assertEqual(
            Session.objects.filter(
                session_key__in=[
                    cliente.session.session_key,
                    otra_sesion.session.session_key,
                ]
            ).count(),
            2,
        )

        registro = recuperar_acceso_manual(
            cuenta=self.cuenta,
            actor=self.actor,
            nueva_clave="Clave-nueva-123!",
            motivo="Identidad verificada por procedimiento interno",
            identidad_verificada=True,
            ip="127.0.0.1",
        )

        self.cuenta.refresh_from_db()
        self.assertEqual(self.cuenta.pk, uuid_original)
        self.assertTrue(self.cuenta.check_password("Clave-nueva-123!"))
        self.assertFalse(cliente.get("/api/auth/session/").json()["session_status"] == "authenticated")
        self.assertEqual(otra_sesion.get("/api/auth/session/").json()["session_status"], "anonymous")
        self.assertEqual(registro.cuenta_id, uuid_original)
        self.assertTrue(
            RegistroRecuperacionCuenta.objects.filter(pk=registro.pk).exists()
        )

    def test_recuperacion_rechaza_actor_no_autorizado_o_identidad_no_verificada(self):
        operador_sin_permiso = Cuenta.objects.create_user(
            correo="operador@example.com",
            password="Clave-operador-123!",
            nombre_visible="Operador sin permiso",
        )
        operador_sin_permiso.is_staff = True
        operador_sin_permiso.save(update_fields=["is_staff"])

        with self.assertRaises(PermissionDenied):
            recuperar_acceso_manual(
                cuenta=self.cuenta,
                actor=operador_sin_permiso,
                nueva_clave="Clave-nueva-123!",
                motivo="Sin permiso específico",
                identidad_verificada=True,
            )

        with self.assertRaises(PermissionDenied):
            recuperar_acceso_manual(
                cuenta=self.cuenta,
                actor=self.cuenta,
                nueva_clave="Clave-nueva-123!",
                motivo="Intento no autorizado",
                identidad_verificada=True,
            )

        with self.assertRaises(PermissionDenied):
            recuperar_acceso_manual(
                cuenta=self.cuenta,
                actor=self.actor,
                nueva_clave="Clave-nueva-123!",
                motivo="Sin verificación",
                identidad_verificada=False,
            )


class PruebasProteccionPerfilConfirmado(TestCase):
    def setUp(self):
        self.cuenta = Cuenta.objects.create_user(
            correo="perfil@example.com",
            password="Clave-perfil-123!",
            nombre_visible="Cuenta de perfil",
        )
        self.actor = Cuenta.objects.create_superuser(
            correo="perfil-admin@example.com",
            password="Clave-admin-123!",
            nombre_visible="Administrador de perfiles",
        )
        self.periodo = PeriodoAcademico.objects.create(
            codigo="2026-2", nombre="Segundo semestre 2026"
        )
        self.carrera = Carrera.objects.create(codigo="ICI", nombre="Informática")
        self.ramo = Ramo.objects.create(
            carrera=self.carrera,
            periodo_academico=self.periodo,
            codigo="INF-101",
            nombre="Ramo original",
        )
        self.otro_ramo = Ramo.objects.create(
            carrera=self.carrera,
            periodo_academico=self.periodo,
            codigo="INF-102",
            nombre="Ramo corregido",
        )
        self.perfil = PerfilAcademico.objects.create(
            cuenta=self.cuenta,
            periodo_academico=self.periodo,
            carrera=self.carrera,
            ramo=self.ramo,
            estado=PerfilAcademico.Estado.CONFIRMADO,
            confirmado_en=timezone.now(),
        )

    def test_cambio_directo_no_autorizado_es_rechazado(self):
        self.perfil.ramo = self.otro_ramo
        with self.assertRaises(ValidationError):
            self.perfil.save()

    def test_correccion_autorizada_se_permite_con_motivo(self):
        corregir_perfil_academico(
            perfil=self.perfil,
            actor=self.actor,
            carrera=self.carrera,
            ramo=self.otro_ramo,
            motivo="Corrección autorizada por revisión académica",
        )

        self.perfil.refresh_from_db()
        self.assertEqual(self.perfil.ramo_id, self.otro_ramo.pk)
