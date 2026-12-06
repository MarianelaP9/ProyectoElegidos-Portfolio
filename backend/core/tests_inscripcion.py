from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .models import AuditoriaCuenta, Carrera, Cuenta, Evento, HabilitacionVotoEvento, PerfilAcademico, PeriodoAcademico, Proyecto, Ramo, Voto
from .servicios_autenticacion import validar_cuenta


@override_settings(
    CORREO_CONFIGURADO=True,
    MIDDLEWARE=[m for m in settings.MIDDLEWARE if "whitenoise" not in m],
    STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}},
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class PruebasInscripcion(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.periodo = PeriodoAcademico.objects.create(codigo="2026-2", nombre="Segundo semestre 2026")
        self.carrera = Carrera.objects.create(codigo="ICI", nombre="Ingeniería Civil Informática")
        self.ramo = Ramo.objects.create(codigo="INF1", nombre="Programación", carrera=self.carrera, periodo_academico=self.periodo)
        self.datos = {
            "display_name": "Estudiante UA", "email": "persona@campus.example.test",
            "academic_term_id": str(self.periodo.pk), "career_id": str(self.carrera.pk), "course_id": str(self.ramo.pk),
            "password": "Una-clave-muy-segura-482!",
            "password_confirmation": "Una-clave-muy-segura-482!",
        }

    def post(self, datos=None):
        token = self.client.get("/api/auth/csrf/").json()["csrf_token"]
        return self.client.post("/api/auth/register/", self.datos if datos is None else datos, content_type="application/json", HTTP_X_CSRFTOKEN=token)

    def datos_estudiante(self):
        return dict(self.datos)

    def test_solicitud_de_invitado_no_se_acepta(self):
        respuesta = self.post({**self.datos, "participant_type": "guest"})
        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(Cuenta.objects.exists())

    def test_nombre_simple_puntos_y_mayusculas_en_correo(self):
        for correo in ('perez@campus.example.test', 'juan.perez@campus.example.test', ' ANA.PEREZ@CAMPUS.EXAMPLE.TEST '):
            self.assertEqual(self.post({**self.datos, 'email': correo}).status_code, 201)
        self.assertEqual(Cuenta.objects.count(), 3)

    def test_estudiante_guarda_declaracion_pendiente_sin_habilitar_voto(self):
        respuesta = self.post(self.datos_estudiante())
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        perfil = PerfilAcademico.objects.select_related("cuenta").get()
        self.assertEqual(perfil.carrera, self.carrera)
        self.assertEqual(perfil.ramo, self.ramo)
        self.assertEqual(perfil.periodo_academico, self.periodo)
        self.assertEqual(perfil.estado, PerfilAcademico.Estado.PENDIENTE)
        self.assertIsNone(perfil.confirmado_en)
        self.assertFalse(perfil.cuenta.validado)

    def test_estudiante_exige_catalogo_completo_coherente_y_activo(self):
        for campo in ("academic_term_id", "career_id", "course_id"):
            datos = self.datos_estudiante()
            del datos[campo]
            with self.subTest(campo=campo):
                respuesta = self.post(datos)
                self.assertEqual(respuesta.status_code, 422)
                self.assertIn(campo, respuesta.json()["error"]["details"])
        otra = Carrera.objects.create(codigo="OTRA", nombre="Otra carrera")
        self.assertEqual(self.post({**self.datos_estudiante(), "career_id": str(otra.pk)}).status_code, 422)
        otro_periodo = PeriodoAcademico.objects.create(codigo="2027-1", nombre="Otro semestre")
        self.assertEqual(self.post({**self.datos_estudiante(), "academic_term_id": str(otro_periodo.pk)}).status_code, 422)
        for modelo, obj, campo in ((Ramo, self.ramo, "esta_activo"), (Carrera, self.carrera, "esta_activa"), (PeriodoAcademico, self.periodo, "esta_activo")):
            modelo.objects.filter(pk=obj.pk).update(**{campo: False})
            self.assertEqual(self.post(self.datos_estudiante()).status_code, 422)
            modelo.objects.filter(pk=obj.pk).update(**{campo: True})
        self.assertFalse(Cuenta.objects.exists())

    def test_registro_publico_rechaza_roles_y_campos_desconocidos(self):
        self.assertEqual(self.post({**self.datos_estudiante(), "participant_type": "guest"}).status_code, 400)
        self.assertEqual(self.post({**self.datos, "participant_type": "entrepreneur"}).status_code, 400)
        self.assertFalse(Cuenta.objects.exists())

    def test_no_acepta_inyeccion_de_permisos_ni_formatos_json_incorrectos(self):
        for campo in ("validado", "is_staff", "is_superuser", "is_active", "rol", "user_permissions", "groups"):
            with self.subTest(campo=campo):
                self.assertEqual(self.post({**self.datos, campo: "true"}).status_code, 400)
        for valor in (None, True, [], {}, 123):
            self.assertEqual(self.post({**self.datos, "display_name": valor}).status_code, 400)
        self.assertFalse(Cuenta.objects.exists())

    def test_valida_correo_nombre_y_claves_con_errores_por_campo(self):
        casos = [
            ({"email": "invalido"}, "email"), ({"display_name": "   "}, "display_name"),
            ({"display_name": "a" * 161}, "display_name"),
            ({"password_confirmation": "distinta"}, "password_confirmation"),
            ({"password": "12345678", "password_confirmation": "12345678"}, "password"),
            ({"password": "abc", "password_confirmation": "abc"}, "password"),
            ({"password": "Estudiante UA", "password_confirmation": "Estudiante UA"}, "password"),
        ]
        for cambios, campo in casos:
            with self.subTest(cambios=cambios):
                respuesta = self.post({**self.datos, **cambios})
                self.assertEqual(respuesta.status_code, 422, respuesta.content)
                self.assertIn(campo, respuesta.json()["error"]["details"])
                self.assertNotIn(self.datos["password"], respuesta.content.decode())
        self.assertFalse(Cuenta.objects.exists())

    def test_correo_duplicado_normalizado_no_sobrescribe_cuenta(self):
        self.assertEqual(self.post().status_code, 201)
        cuenta = Cuenta.objects.get()
        cuenta.validado = True
        cuenta.save(update_fields=["validado"])
        respuesta = self.post({**self.datos_estudiante(), "email": " PERSONA@CAMPUS.EXAMPLE.TEST "})
        self.assertEqual(respuesta.status_code, 422)
        self.assertIn("email", respuesta.json()["error"]["details"])
        cuenta.refresh_from_db()
        self.assertTrue(cuenta.validado)
        self.assertEqual(Cuenta.objects.count(), 1)

    def test_fallo_guardando_perfil_revierte_cuenta_y_auditoria(self):
        with patch("core.servicios_inscripcion.PerfilAcademico.objects.create", side_effect=IntegrityError("fallo simulado")):
            respuesta = self.post(self.datos_estudiante())
        self.assertEqual(respuesta.status_code, 500)
        self.assertNotIn("simulado", respuesta.content.decode())
        self.assertFalse(Cuenta.objects.exists())
        self.assertFalse(AuditoriaCuenta.objects.exists())

    def test_csrf_metodos_json_y_sesion_previa(self):
        self.assertEqual(self.client.post("/api/auth/register/", self.datos, content_type="application/json").status_code, 403)
        self.assertEqual(self.client.get("/api/auth/register/").status_code, 405)
        token = self.client.get("/api/auth/csrf/").json()["csrf_token"]
        self.assertEqual(self.client.post("/api/auth/register/", self.datos, HTTP_X_CSRFTOKEN=token).status_code, 415)
        for cuerpo in ("[]", "null", "{"):
            self.assertEqual(self.client.post("/api/auth/register/", cuerpo, content_type="application/json", HTTP_X_CSRFTOKEN=token).status_code, 400)
        cuenta = Cuenta.objects.create_user("existente@example.com", password="Clave-482!")
        self.client.force_login(cuenta)
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(Cuenta.objects.count(), 1)

    @override_settings(MAXIMAS_INSCRIPCIONES_POR_IP=2)
    def test_limite_por_ip_incluye_exitos_y_no_se_elude_cambiando_correo(self):
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(self.post({**self.datos, "email": "otra@campus.example.test"}).status_code, 201)
        respuesta = self.post({**self.datos, "email": "tercera@campus.example.test"})
        self.assertEqual(respuesta.status_code, 429)
        self.assertGreater(int(respuesta["Retry-After"]), 0)
        self.assertEqual(Cuenta.objects.count(), 2)

    def test_opciones_publicas_solo_exponen_catalogo_activo(self):
        self.ramo.esta_activo = False
        self.ramo.save()
        PeriodoAcademico.objects.create(codigo="PASADO", nombre="Período inactivo", esta_activo=False)
        Carrera.objects.create(codigo="INACTIVA", nombre="Carrera inactiva", esta_activa=False)
        respuesta = self.client.get("/api/auth/registration-options/")
        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()
        self.assertEqual(len(datos["academic_terms"]), 1)
        self.assertEqual(len(datos["careers"]), 1)
        self.assertEqual(datos["courses"], [])
        self.assertTrue(datos["password_help"])
        self.assertEqual(set(datos), {"academic_terms", "careers", "courses", "password_help"})

    def confirmar(self, token):
        csrf = self.client.get('/api/auth/csrf/').json()['csrf_token']
        return self.client.post('/api/auth/confirm-registration/', {'token': token},
            content_type='application/json', HTTP_X_CSRFTOKEN=csrf)

    def token_enviado(self):
        import re
        from django.core import mail
        return re.search(r'#token=(\S+)', mail.outbox[-1].body).group(1)

    def test_correo_institucional_y_confirmacion_antes_del_acceso(self):
        for correo in ('persona@gmail.com', 'persona@example.test', 'persona@correo.example.test',
                       'persona@campus.example.test.evil.com'):
            self.assertEqual(self.post({**self.datos, 'email': correo}).status_code, 422)
        self.assertFalse(Cuenta.objects.exists())
        self.assertEqual(self.post().status_code, 201)
        cuenta = Cuenta.objects.get()
        self.assertFalse(cuenta.is_active)
        csrf = self.client.get('/api/auth/csrf/').json()['csrf_token']
        datos = {'login': cuenta.correo, 'password': self.datos['password']}
        self.assertEqual(self.client.post('/api/auth/login/', datos, content_type='application/json', HTTP_X_CSRFTOKEN=csrf).status_code, 401)
        token = self.token_enviado()
        self.assertEqual(self.confirmar(token).status_code, 200)
        self.assertEqual(self.confirmar(token).status_code, 400)
        cuenta.refresh_from_db()
        self.assertTrue(cuenta.is_active)
        self.assertTrue(cuenta.validado)
        csrf = self.client.get('/api/auth/csrf/').json()['csrf_token']
        self.assertEqual(self.client.post('/api/auth/login/', datos, content_type='application/json', HTTP_X_CSRFTOKEN=csrf).status_code, 200)

    def test_token_expirado_alterado_y_csrf(self):
        self.post()
        token = self.token_enviado()
        self.assertEqual(self.confirmar(token + 'x').status_code, 400)
        import time
        with patch('django.core.signing.time.time', return_value=time.time() + 30 * 60 + 1):
            self.assertEqual(self.confirmar(token).status_code, 400)
        self.assertEqual(self.client.post('/api/auth/confirm-registration/', {'token': token}, content_type='application/json').status_code, 403)
        self.assertFalse(Cuenta.objects.get().is_active)

    @override_settings(CORREO_CONFIGURADO=False)
    def test_sin_proveedor_no_crea_cuenta(self):
        self.assertEqual(self.post().status_code, 503)
        self.assertFalse(Cuenta.objects.exists())

    def test_fallo_smtp_revierte_inscripcion(self):
        with patch('django.core.mail.backends.locmem.EmailBackend.send_messages', side_effect=OSError):
            self.assertEqual(self.post().status_code, 503)
        self.assertFalse(Cuenta.objects.exists())
        self.assertFalse(PerfilAcademico.objects.exists())

    def reenviar(self):
        csrf = self.client.get('/api/auth/csrf/').json()['csrf_token']
        return self.client.post('/api/auth/resend-registration/', {'email': self.datos['email']},
            content_type='application/json', HTTP_X_CSRFTOKEN=csrf)

    def habilitar_reenvio(self):
        AuditoriaCuenta.objects.filter(operacion='confirmacion_estudiante_enviada').update(
            creado_en=timezone.now() - timedelta(hours=1, seconds=1))

    def test_pendiente_ofrece_reenvio_y_reemplaza_el_enlace(self):
        self.post()
        primero = self.token_enviado()
        self.assertEqual(self.post().status_code, 429)
        self.assertEqual(self.reenviar().status_code, 429)
        self.habilitar_reenvio()
        respuesta = self.post({**self.datos, 'display_name': 'Otro nombre', 'password': 'Otra-clave-482!', 'password_confirmation': 'Otra-clave-482!'})
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(respuesta.json()['error']['code'], 'EMAIL_CONFIRMATION_PENDING')
        self.assertEqual(self.reenviar().status_code, 200)
        segundo = self.token_enviado()
        self.assertNotEqual(primero, segundo)
        self.assertEqual(self.confirmar(primero).status_code, 400)
        self.assertEqual(self.confirmar(segundo).status_code, 200)
        self.assertEqual(Cuenta.objects.count(), 1)
        cuenta = Cuenta.objects.get()
        self.assertEqual(cuenta.nombre_visible, self.datos['display_name'])
        self.assertTrue(cuenta.check_password(self.datos['password']))

    def test_enlace_vigente_durante_treinta_minutos(self):
        import time
        self.post()
        token = self.token_enviado()
        with patch('django.core.signing.time.time', return_value=time.time() + 30 * 60 - 5):
            self.assertEqual(self.confirmar(token).status_code, 200)

    def test_espera_cinco_minutos_desde_cada_envio(self):
        from django.core import mail
        self.post()
        enviado = AuditoriaCuenta.objects.get(operacion='confirmacion_estudiante_enviada').creado_en
        with patch('core.servicios_inscripcion.timezone.now', return_value=enviado + timedelta(seconds=299)):
            intento = self.post()
            self.assertEqual(intento.status_code, 429)
            self.assertEqual(intento.json()['error']['code'], 'EMAIL_COOLDOWN')
            self.assertEqual(intento['Retry-After'], '1')
            self.assertEqual(self.reenviar().status_code, 429)
            self.assertEqual(len(mail.outbox), 1)
        with patch('core.servicios_inscripcion.timezone.now', return_value=enviado + timedelta(seconds=300)):
            self.assertEqual(self.post().json()['error']['code'], 'EMAIL_CONFIRMATION_PENDING')
            self.assertEqual(self.reenviar().status_code, 200)
            self.assertEqual(self.post().status_code, 429)
            self.assertEqual(self.reenviar().status_code, 429)
            self.assertEqual(len(mail.outbox), 2)

    def test_validado_no_ofrece_reenvio_ni_envia(self):
        self.post()
        self.confirmar(self.token_enviado())
        self.assertEqual(self.post().status_code, 422)
        self.assertEqual(self.reenviar().status_code, 409)
        from django.core import mail
        self.assertEqual(len(mail.outbox), 1)

    def test_inscripcion_vencida_puede_reenviar_y_confirmar(self):
        import time
        self.post()
        primero = self.token_enviado()
        self.habilitar_reenvio()
        with patch('django.core.signing.time.time', return_value=time.time() + 3601):
            self.assertEqual(self.confirmar(primero).status_code, 400)
            self.assertEqual(self.post().json()['error']['code'], 'EMAIL_CONFIRMATION_PENDING')
            self.assertEqual(self.reenviar().status_code, 200)
            self.assertEqual(self.confirmar(self.token_enviado()).status_code, 200)

    def test_reenvio_fallido_conserva_el_enlace_anterior(self):
        self.post()
        primero = self.token_enviado()
        self.habilitar_reenvio()
        with patch('django.core.mail.backends.locmem.EmailBackend.send_messages', side_effect=OSError):
            self.assertEqual(self.reenviar().status_code, 503)
        self.assertEqual(AuditoriaCuenta.objects.filter(operacion='confirmacion_estudiante_enviada').count(), 1)
        self.assertEqual(self.confirmar(primero).status_code, 200)

    def test_reenvio_no_reactiva_desactivados_ya_confirmados(self):
        self.post()
        self.confirmar(self.token_enviado())
        Cuenta.objects.update(is_active=False, validado=False)
        self.assertEqual(self.post().status_code, 422)
        self.assertEqual(self.reenviar().status_code, 409)
