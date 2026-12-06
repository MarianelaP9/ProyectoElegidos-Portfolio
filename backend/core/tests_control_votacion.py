from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from .models import Cuenta, Evento, PeriodoAcademico, RegistroCambioEvento


class ControlVotacionTests(TestCase):
    def setUp(self):
        ahora = timezone.now()
        periodo = PeriodoAcademico.objects.create(
            codigo="2026-CV", nombre="Control votación"
        )
        self.evento = Evento.objects.create(
            periodo_academico=periodo,
            titulo="Consultoría",
            descripcion="Ensayo",
            estado_publicacion="published",
            votacion_abre=ahora + timedelta(days=1),
            votacion_cierra=ahora + timedelta(days=2),
        )
        self.admin = Cuenta.objects.create_superuser(
            "control-admin@example.invalid", "Clave-segura-123!", nombre_visible="Admin"
        )
        self.auditor = Cuenta.objects.create_user(
            "control-auditor@example.invalid", "Clave-segura-123!", nombre_visible="Auditor", es_auditor=True
        )
        self.estudiante = Cuenta.objects.create_user(
            "control-estudiante@example.invalid", "Clave-segura-123!", nombre_visible="Estudiante", rol=Cuenta.Rol.ESTUDIANTE, validado=True
        )

    def test_admin_y_auditor_pueden_abrir_y_cerrar_repetidamente(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get("/api/gestion-votacion/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["events"][0]["voting_status"], "scheduled")

        for cuenta, accion, esperado in (
            (self.admin, "open", "open"),
            (self.auditor, "close", "closed"),
            (self.admin, "open", "open"),
        ):
            self.client.force_login(cuenta)
            respuesta = self.client.post(
                f"/api/gestion-votacion/{self.evento.pk}/",
                {"action": accion},
                content_type="application/json",
            )
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(respuesta.json()["voting_status"], esperado)

        self.assertEqual(RegistroCambioEvento.objects.filter(evento=self.evento).count(), 3)

    def test_cuenta_comun_no_puede_controlar(self):
        self.client.force_login(self.estudiante)
        self.assertEqual(self.client.get("/api/gestion-votacion/").status_code, 403)
        self.assertEqual(self.client.post(
            f"/api/gestion-votacion/{self.evento.pk}/",
            {"action": "open"},
            content_type="application/json",
        ).status_code, 403)
