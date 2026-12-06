import secrets
CLAVE_FICTICIA = secrets.token_urlsafe(24)
import re
import smtplib
from datetime import timedelta
from importlib import import_module
from types import SimpleNamespace
from unittest import mock

from django.apps import apps
from django.core import mail
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import AuditoriaCuenta, Cuenta, EnvioInvitacion
from .servicios_correo import ASUNTO_INVITACION

CORREO_ACTIVO = {
    "CORREO_CONFIGURADO": True,
    "URL_PLATAFORMA": "https://proyectos-ua.example.invalid",
}


def clave_del_correo(mensaje):
    return re.search(r"Contraseña: (\S+)", mensaje.body).group(1)


class InvitacionesBase(TestCase):
    def setUp(self):
        self.auditor = Cuenta.objects.create_user("auditor@example.org", es_auditor=True, nombre_visible="Auditora")
        self.invitado = Cuenta.objects.create_user("ana@example.org", rol=Cuenta.Rol.CLIENTE, nombre_visible="Ana Pérez")
        self.invitado.set_unusable_password()
        self.invitado.save()
        self.client.force_login(self.auditor)

    def invitar(self, cuenta):
        return self.client.post(f"/api/gestion-invitados/{cuenta.pk}/invitar/")


class MigracionClavesConfirmadasTests(InvitacionesBase):
    def test_repara_solo_invitaciones_confirmadas_sin_rotaciones_posteriores(self):
        migracion = import_module('core.migrations.0015_conservar_clave_invitados_confirmados')
        ahora = timezone.now()
        for caso in ('confirmada', 'revocada', 'pendiente', 'sin_envio', 'recuperada', 'regenerada', 'reenviada', 'estudiante'):
            with self.subTest(caso=caso):
                cuenta = Cuenta.objects.create_user(
                    f'{caso}@example.org', password=CLAVE_FICTICIA,
                    rol=Cuenta.Rol.ESTUDIANTE if caso == 'estudiante' else Cuenta.Rol.CLIENTE,
                    validado=caso != 'revocada', requiere_cambio_clave=True,
                    credencial_temporal_expira_en=ahora - timedelta(hours=1),
                )
                original = cuenta.password
                if caso != 'sin_envio':
                    EnvioInvitacion.objects.create(
                        cuenta=cuenta, actor=self.auditor, estado='sent',
                        creado_en=ahora - timedelta(hours=3),
                    )
                if caso != 'pendiente':
                    registro = AuditoriaCuenta.objects.create(
                        cuenta=cuenta, actor=cuenta, operacion='acceso_invitado_confirmado',
                    )
                    AuditoriaCuenta.objects.filter(pk=registro.pk).update(creado_en=ahora - timedelta(hours=2))
                if caso in ('recuperada', 'regenerada'):
                    registro = AuditoriaCuenta.objects.create(
                        cuenta=cuenta, actor=self.auditor,
                        operacion='acceso_recuperado' if caso == 'recuperada' else 'credencial_temporal_generada',
                    )
                    AuditoriaCuenta.objects.filter(pk=registro.pk).update(creado_en=ahora - timedelta(minutes=90))
                if caso == 'reenviada':
                    EnvioInvitacion.objects.create(
                        cuenta=cuenta, actor=self.auditor, estado='sent',
                        creado_en=ahora - timedelta(minutes=90),
                    )
                migracion.conservar_claves_confirmadas(apps, SimpleNamespace(connection=connection))
                cuenta.refresh_from_db()
                reparada = caso in ('confirmada', 'revocada')
                self.assertEqual(cuenta.requiere_cambio_clave, not reparada)
                self.assertEqual(cuenta.credencial_temporal_expira_en is None, reparada)
                self.assertEqual(cuenta.password, original)
                self.assertEqual(cuenta.validado, caso != 'revocada')


@override_settings(CORREO_CONFIGURADO=False)
class InvitacionSinConfiguracionTests(InvitacionesBase):
    def test_lista_informa_envio_deshabilitado(self):
        cuerpo = self.client.get("/api/gestion-invitados/").json()
        self.assertFalse(cuerpo["email_enabled"])
        self.assertEqual(cuerpo["items"][0]["status"], "pending")
        self.assertIsNone(cuerpo["items"][0]["invited_at"])

    def test_no_envia_sin_smtp(self):
        respuesta = self.invitar(self.invitado)
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(len(mail.outbox), 0)
        self.invitado.refresh_from_db()
        self.assertFalse(self.invitado.validado)
        self.assertFalse(self.invitado.has_usable_password())


@override_settings(**CORREO_ACTIVO)
class InvitacionTests(InvitacionesBase):
    def test_envia_credencial_que_permite_entrar_y_valida_la_cuenta(self):
        respuesta = self.invitar(self.invitado)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["status"], "sent")
        self.assertEqual(len(mail.outbox), 1)
        mensaje = mail.outbox[0]
        self.assertEqual(mensaje.subject, ASUNTO_INVITACION)
        self.assertEqual(mensaje.to, ["ana@example.org"])
        self.assertIn("Estimada/o Ana Pérez:", mensaje.body)
        self.assertIn("Fecha: Consulte la programación del evento en la plataforma.", mensaje.body)
        self.assertIn("Lugar: Recinto académico de demostración; consulte la ficha del evento.", mensaje.body)
        self.assertNotIn("Universidad Autónoma", mensaje.body)
        self.assertIn("Enlace: https://proyectos-ua.example.invalid/acceso", mensaje.body)
        self.assertIn("Usuario: ana@example.org", mensaje.body)
        self.assertEqual(len(mensaje.alternatives), 1)

        clave = clave_del_correo(mensaje)
        self.invitado.refresh_from_db()
        self.assertFalse(self.invitado.validado)
        self.assertTrue(self.invitado.check_password(clave))
        self.assertAlmostEqual((self.invitado.credencial_temporal_expira_en - timezone.now()).total_seconds(), 3600, delta=10)

        self.client.logout()
        self.assertEqual(self.client.post('/api/auth/login/',
            {'login': self.invitado.correo, 'password': 'incorrecta'}, content_type='application/json').status_code, 401)
        self.invitado.refresh_from_db()
        self.assertFalse(self.invitado.validado)
        acceso = self.client.post(
            "/api/auth/login/", {"login": "ana@example.org", "password": clave}, content_type="application/json",
        )
        self.assertEqual(acceso.status_code, 200)
        self.invitado.refresh_from_db()
        self.assertTrue(self.invitado.validado)
        self.assertFalse(self.invitado.requiere_cambio_clave)
        self.assertIsNone(self.invitado.credencial_temporal_expira_en)
        self.assertEqual(AuditoriaCuenta.objects.filter(cuenta=self.invitado, operacion="acceso_invitado_confirmado").count(), 1)

        # Una revocación posterior se conserva en accesos sucesivos.
        Cuenta.objects.filter(pk=self.invitado.pk).update(validado=False)
        self.client.logout()
        self.assertEqual(self.client.post('/api/auth/login/',
            {'login': self.invitado.correo, 'password': clave}, content_type='application/json').status_code, 200)
        self.invitado.refresh_from_db()
        self.assertFalse(self.invitado.validado)

    def test_primer_ingreso_conserva_la_clave_despues_del_plazo_original(self):
        self.invitar(self.invitado)
        clave = clave_del_correo(mail.outbox[0])
        self.invitado.refresh_from_db()
        expira = self.invitado.credencial_temporal_expira_en
        hash_original = self.invitado.password
        self.client.logout()
        with mock.patch('core.views.timezone.now', return_value=expira - timedelta(seconds=1)):
            respuesta = self.client.post('/api/auth/login/',
                {'login': self.invitado.correo, 'password': clave}, content_type='application/json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(self.client.post('/api/auth/logout/', {}, content_type='application/json').status_code, 200)
        self.assertEqual(self.client.get('/api/auth/session/').json()['session_status'], 'anonymous')
        for fecha in (expira, expira + timedelta(days=7)):
            with self.subTest(fecha=fecha), mock.patch('core.views.timezone.now', return_value=fecha):
                respuesta = self.client.post('/api/auth/login/',
                    {'login': self.invitado.correo, 'password': clave}, content_type='application/json')
                self.assertEqual(respuesta.status_code, 200)
                self.client.logout()
        self.invitado.refresh_from_db()
        self.assertEqual(self.invitado.password, hash_original)
        self.assertFalse(self.invitado.requiere_cambio_clave)
        self.assertIsNone(self.invitado.credencial_temporal_expira_en)
        self.assertEqual(AuditoriaCuenta.objects.filter(
            cuenta=self.invitado, operacion='acceso_invitado_confirmado').count(), 1)

    def test_la_contrasena_no_queda_en_auditoria(self):
        self.invitar(self.invitado)
        clave = clave_del_correo(mail.outbox[0])
        registro = AuditoriaCuenta.objects.get(cuenta=self.invitado, operacion="invitacion_enviada")
        self.assertEqual(registro.actor, self.auditor)
        self.assertNotIn(clave, str(registro.detalle))
        self.assertNotIn(clave, str(EnvioInvitacion.objects.get(cuenta=self.invitado).__dict__))

    def test_clave_expira_exactamente_a_la_hora(self):
        self.invitar(self.invitado)
        clave = clave_del_correo(mail.outbox[0])
        self.invitado.refresh_from_db()
        self.client.logout()
        with mock.patch('core.views.timezone.now', return_value=self.invitado.credencial_temporal_expira_en):
            respuesta = self.client.post('/api/auth/login/',
                {'login': self.invitado.correo, 'password': clave}, content_type='application/json')
        self.assertEqual(respuesta.status_code, 401)
        self.invitado.refresh_from_db()
        self.assertFalse(self.invitado.validado)
        self.assertTrue(self.invitado.requiere_cambio_clave)
        self.assertIsNotNone(self.invitado.credencial_temporal_expira_en)
        self.assertFalse(AuditoriaCuenta.objects.filter(
            cuenta=self.invitado, operacion='acceso_invitado_confirmado').exists())

    def test_lista_muestra_estado_enviado(self):
        self.invitar(self.invitado)
        cuerpo = self.client.get("/api/gestion-invitados/").json()
        self.assertTrue(cuerpo["email_enabled"])
        self.assertEqual(cuerpo["not_invited"], 0)
        self.assertEqual(cuerpo["items"][0]["status"], "sent")
        self.assertIsNotNone(cuerpo["items"][0]["invited_at"])

    def test_reenvio_individual_inmediato_reemplaza_la_contrasena(self):
        self.assertEqual(self.invitar(self.invitado).status_code, 200)
        primera = clave_del_correo(mail.outbox[0])
        self.invitado.refresh_from_db()
        credencial_anterior = self.invitado
        self.assertEqual(self.invitar(self.invitado).status_code, 200)
        segunda = clave_del_correo(mail.outbox[1])
        self.assertNotEqual(primera, segunda)
        vigente = Cuenta.objects.get(pk=self.invitado.pk)
        self.assertFalse(vigente.check_password(primera))
        self.assertTrue(vigente.check_password(segunda))
        self.assertFalse(vigente.validado)
        self.assertAlmostEqual((vigente.credencial_temporal_expira_en - timezone.now()).total_seconds(), 3600, delta=10)

        self.client.logout()
        # El acceso había verificado la contraseña anterior justo antes del reenvío.
        with mock.patch('core.views.authenticate', return_value=credencial_anterior):
            respuesta = self.client.post('/api/auth/login/',
                {'login': self.invitado.correo, 'password': primera}, content_type='application/json')
        self.assertEqual(respuesta.status_code, 401)
        self.assertFalse(Cuenta.objects.get(pk=self.invitado.pk).validado)
        respuesta = self.client.post('/api/auth/login/',
            {'login': self.invitado.correo, 'password': segunda}, content_type='application/json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(Cuenta.objects.get(pk=self.invitado.pk).validado)

    def test_reenvio_individual_fallido_conserva_la_credencial(self):
        self.invitar(self.invitado)
        clave = clave_del_correo(mail.outbox[0])
        self.invitado.refresh_from_db()
        expira = self.invitado.credencial_temporal_expira_en
        with mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages',
                        side_effect=smtplib.SMTPServerDisconnected):
            self.assertEqual(self.invitar(self.invitado).status_code, 502)
        self.invitado.refresh_from_db()
        self.assertTrue(self.invitado.check_password(clave))
        self.assertEqual(self.invitado.credencial_temporal_expira_en, expira)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.client.get('/api/gestion-invitados/').json()['not_invited'], 0)

    def test_fallo_smtp_no_cambia_la_cuenta(self):
        with mock.patch("django.core.mail.backends.locmem.EmailBackend.send_messages",
                        side_effect=smtplib.SMTPServerDisconnected("caído")):
            respuesta = self.invitar(self.invitado)
        self.assertEqual(respuesta.status_code, 502)
        self.invitado.refresh_from_db()
        self.assertFalse(self.invitado.validado)
        self.assertFalse(self.invitado.has_usable_password())
        envio = EnvioInvitacion.objects.get(cuenta=self.invitado)
        self.assertEqual((envio.estado, envio.error), ("failed", "SMTPServerDisconnected"))
        self.assertFalse(AuditoriaCuenta.objects.filter(operacion="invitacion_enviada").exists())
        self.assertEqual(self.client.get("/api/gestion-invitados/").json()["items"][0]["status"], "failed")

    def test_usuario_comun_no_puede_invitar(self):
        self.client.force_login(self.invitado)
        self.assertEqual(self.invitar(self.invitado).status_code, 403)
        self.assertEqual(len(mail.outbox), 0)

    def test_no_invita_cuentas_que_no_son_de_invitado(self):
        estudiante = Cuenta.objects.create_user("alumno@example.org", rol=Cuenta.Rol.ESTUDIANTE)
        self.assertEqual(self.invitar(estudiante).status_code, 404)
        self.assertEqual(self.invitar(self.auditor).status_code, 404)
        self.assertEqual(len(mail.outbox), 0)

    def test_no_invita_cuentas_deshabilitadas(self):
        self.invitado.is_active = False
        self.invitado.save()
        self.assertEqual(self.invitar(self.invitado).status_code, 404)
        self.assertEqual(len(mail.outbox), 0)


@override_settings(LOTE_INVITACIONES=2, **CORREO_ACTIVO)
class InvitacionMasivaTests(InvitacionesBase):
    def test_excluye_ingresados_y_validados_del_listado_disponible_y_del_envio(self):
        self.invitar(self.invitado)
        clave = clave_del_correo(mail.outbox[0])
        self.client.logout()
        self.assertEqual(self.client.post('/api/auth/login/',
            {'login': self.invitado.correo, 'password': clave}, content_type='application/json').status_code, 200)
        self.client.force_login(self.auditor)
        EnvioInvitacion.objects.filter(cuenta=self.invitado).update(creado_en=timezone.now() - timedelta(hours=2))
        # También se excluyen cuentas habilitadas previamente y accesos históricos.
        Cuenta.objects.create_user('validado@example.org', rol=Cuenta.Rol.CLIENTE, validado=True)
        Cuenta.objects.create_user('historico@example.org', rol=Cuenta.Rol.CLIENTE, last_login=timezone.now())
        pendiente = Cuenta.objects.create_user('pendiente@example.org', rol=Cuenta.Rol.CLIENTE)
        # Conservar el bloqueo incluso si se retira la habilitación posteriormente.
        Cuenta.objects.filter(pk=self.invitado.pk).update(validado=False, last_login=None)
        listado = self.client.get('/api/gestion-invitados/').json()
        self.assertEqual(listado['not_invited'], 1)
        estados = {i['id']: i['has_logged_in'] for i in listado['items']}
        self.assertTrue(estados[str(self.invitado.pk)])
        self.assertFalse(estados[str(pendiente.pk)])
        anterior = Cuenta.objects.get(pk=self.invitado.pk).password
        respuesta = self.invitar(self.invitado)
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(respuesta.json()['error']['code'], 'GUEST_ALREADY_LOGGED_IN')
        self.assertEqual(Cuenta.objects.get(pk=self.invitado.pk).password, anterior)
        resultado = self.client.post('/api/gestion-invitados/invitar-pendientes/').json()
        self.assertEqual((resultado['sent'], resultado['remaining']), (1, 0))
        self.assertEqual([m.to for m in mail.outbox], [['ana@example.org'], ['pendiente@example.org']])

    def test_envia_por_lotes_hasta_completar(self):
        for nombre in ("beto", "carla"):
            Cuenta.objects.create_user(f"{nombre}@example.org", rol=Cuenta.Rol.CLIENTE, nombre_visible=nombre)
        primera = self.client.post("/api/gestion-invitados/invitar-pendientes/").json()
        self.assertEqual((primera['sent'], primera['failed'], primera['remaining']), (2, 0, 1))
        segunda = self.client.post("/api/gestion-invitados/invitar-pendientes/").json()
        self.assertEqual((segunda['sent'], segunda['failed'], segunda['remaining']), (1, 0, 0))
        self.assertEqual(len(mail.outbox), 3)
        tercera = self.client.post("/api/gestion-invitados/invitar-pendientes/").json()
        self.assertEqual(tercera['sent'], 0)
        self.assertEqual(len(mail.outbox), 3)

    def test_reintenta_fallidos_y_excluye_invitados_bloqueados(self):
        fallido = Cuenta.objects.create_user("fallido@example.org", rol=Cuenta.Rol.CLIENTE)
        EnvioInvitacion.objects.create(cuenta=fallido, actor=self.auditor, estado="failed", error="SMTPException")
        self.invitar(self.invitado)
        resultado = self.client.post("/api/gestion-invitados/invitar-pendientes/").json()
        self.assertEqual(resultado['sent'], 1)
        self.assertEqual(len(mail.outbox), 2)

    def test_masivo_reenvia_solo_al_cumplirse_una_hora_del_ultimo_envio(self):
        self.invitar(self.invitado)
        self.assertEqual(self.invitar(self.invitado).status_code, 200)
        ultimo = EnvioInvitacion.objects.filter(cuenta=self.invitado).latest('creado_en')
        with mock.patch('core.servicios_correo.timezone.now', return_value=ultimo.creado_en + timedelta(seconds=3599)):
            self.assertEqual(self.client.get('/api/gestion-invitados/').json()['not_invited'], 0)
            resultado = self.client.post('/api/gestion-invitados/invitar-pendientes/').json()
            self.assertEqual(resultado['sent'], 0)
        self.assertEqual(len(mail.outbox), 2)
        with mock.patch('core.servicios_correo.timezone.now', return_value=ultimo.creado_en + timedelta(hours=1)):
            self.assertEqual(self.client.get('/api/gestion-invitados/').json()['not_invited'], 1)
            resultado = self.client.post('/api/gestion-invitados/invitar-pendientes/').json()
            self.assertEqual(resultado['sent'], 1)
        self.assertEqual(len(mail.outbox), 3)

    def test_fallos_no_se_repiten_en_el_mismo_masivo(self):
        with mock.patch('django.core.mail.backends.locmem.EmailBackend.send_messages', side_effect=smtplib.SMTPException):
            primero = self.client.post('/api/gestion-invitados/invitar-pendientes/').json()
            segundo = self.client.post('/api/gestion-invitados/invitar-pendientes/',
                {'exclude_ids': primero['attempted_ids']}, content_type='application/json').json()
        self.assertEqual(primero['failed'], 1)
        self.assertEqual(segundo['failed'], 0)

    def test_envio_masivo_requiere_permiso(self):
        self.client.force_login(self.invitado)
        self.assertEqual(self.client.post("/api/gestion-invitados/invitar-pendientes/").status_code, 403)
