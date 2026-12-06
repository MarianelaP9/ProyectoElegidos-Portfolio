from datetime import timedelta
from io import BytesIO
from uuid import uuid4

from django.test import TestCase, override_settings
from django.utils import timezone
from openpyxl import load_workbook

from .models import Carrera, Cuenta, Evento, PerfilAcademico, PeriodoAcademico, Proyecto, Ramo, Voto
from .servicios_votacion import ErrorVotacion, registrar_voto
from .tests_votacion import AJUSTES


@override_settings(**AJUSTES)
class PruebasAuditoria(TestCase):
    def setUp(self):
        ahora = timezone.now()
        self.periodo = PeriodoAcademico.objects.create(codigo="AUD", nombre="2026-2")
        self.carrera = Carrera.objects.create(codigo="ICI", nombre="Ingeniería Civil Informática")
        self.ramo = Ramo.objects.create(carrera=self.carrera, periodo_academico=self.periodo, codigo="CON", nombre="Consultoría Informática")
        self.consultoria = Evento.objects.create(
            periodo_academico=self.periodo, titulo="Consultoria", descripcion="Muestra",
            estado_publicacion="published", votacion_abre=ahora - timedelta(hours=1), votacion_cierra=ahora + timedelta(hours=2),
        )
        self.especialidad = Evento.objects.create(
            periodo_academico=self.periodo, titulo="Especialidad III", descripcion="Muestra",
            estado_publicacion="published", votacion_abre=ahora - timedelta(hours=1), votacion_cierra=ahora + timedelta(hours=2),
        )
        self.portal = Proyecto.objects.create(evento=self.consultoria, titulo="Portal Integrado", resumen="Resumen", descripcion="Ficha", estado_publicacion="published", es_elegible=True)
        self.lumi = Proyecto.objects.create(evento=self.especialidad, titulo="LumiControl", resumen="Resumen", descripcion="Ficha", estado_publicacion="published", es_elegible=True)
        self.ana = Cuenta.objects.create_user("ana@example.invalid", nombre_visible="Ana Pérez", rol=Cuenta.Rol.ESTUDIANTE, validado=True)
        PerfilAcademico.objects.create(
            cuenta=self.ana, periodo_academico=self.periodo, carrera=self.carrera, ramo=self.ramo,
            estado="confirmed", confirmado_en=ahora,
        )
        self.luis = Cuenta.objects.create_user(
            "luis@example.invalid", nombre_visible="=Luis Invitado", rol=Cuenta.Rol.CLIENTE,
            telefono="+56911111111", institucion="Colegio Ejemplo",
        )
        self.inactiva = Cuenta.objects.create_user("off@example.invalid", nombre_visible="Cuenta Detenida", rol=Cuenta.Rol.ESTUDIANTE, is_active=False)
        self.auditor = Cuenta.objects.create_user(
            "alvaro.auditoria@example.invalid", password="Clave-auditor-123!",
            nombre_visible="Alvaro", rol=Cuenta.Rol.EMPRENDEDOR, es_auditor=True,
        )
        self.staff = Cuenta.objects.create_superuser("operador@example.invalid", password="Clave-operador-123!", nombre_visible="Operador")
        Voto.objects.create(evento=self.consultoria, cuenta=self.ana, proyecto=self.portal, clave_idempotencia=uuid4(), tipo_votante=self.ana.rol)
        self.client.force_login(self.auditor)

    def libro(self, ruta):
        respuesta = self.client.get(ruta)
        self.assertEqual(respuesta.status_code, 200, respuesta.content[:300])
        self.assertEqual(respuesta["Cache-Control"], "no-store")
        self.assertIn("spreadsheetml", respuesta["Content-Type"])
        hoja = load_workbook(BytesIO(respuesta.content)).active
        return [tuple(celda.value for celda in fila) for fila in hoja.iter_rows(min_row=4)]

    def test_solo_el_auditor_entra_y_el_panel_no_muestra_votos_nominales(self):
        self.client.logout()
        anonimo = self.client.get("/api/auditoria/")
        self.assertEqual(anonimo.status_code, 401)
        self.assertEqual(anonimo.json()["error"]["code"], "AUTH_REQUIRED")
        self.client.force_login(self.ana)
        prohibido = self.client.get("/api/auditoria/")
        self.assertEqual(prohibido.status_code, 403)
        self.assertEqual(prohibido.json()["error"]["code"], "AUDIT_FORBIDDEN")
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get("/api/auditoria/estudiantes/").status_code, 403)
        self.client.force_login(self.auditor)
        panel = self.client.get("/api/auditoria/")
        self.assertEqual(panel.status_code, 200)
        self.assertEqual(panel["Cache-Control"], "no-store")
        datos = panel.json()
        self.assertEqual(datos["students_count"], 2)
        self.assertEqual(datos["guests_count"], 1)
        texto = panel.content.decode()
        for secreto in (self.ana.correo, self.luis.correo, self.auditor.correo, "Portal Integrado"):
            if secreto == "Portal Integrado":
                self.assertIn(secreto, texto)
            else:
                self.assertNotIn(secreto, texto)
        consultoria = next(categoria for categoria in datos["categories"] if categoria["key"] == "consultoria")
        self.assertEqual(consultoria["events"][0]["total_votes"], 1)
        self.assertEqual(consultoria["events"][0]["results"][0]["rank"], 1)

    def test_excel_de_inscripciones_separa_estudiantes_e_invitados(self):
        estudiantes = self.libro("/api/auditoria/estudiantes/")
        self.assertEqual(estudiantes[0][:2], ("Nombre", "Correo"))
        nombres = {fila[0] for fila in estudiantes[1:]}
        self.assertEqual(nombres, {"Ana Pérez", "Cuenta Detenida"})
        ana = next(fila for fila in estudiantes if fila[0] == "Ana Pérez")
        self.assertEqual(ana[1], "ana@example.invalid")
        self.assertEqual(ana[2], "Ingeniería Civil Informática")
        self.assertEqual(ana[5], "Sí")
        invitados = self.libro("/api/auditoria/invitados/")
        self.assertEqual(len(invitados), 2)
        self.assertEqual(invitados[1][0], "'=Luis Invitado")
        self.assertEqual(invitados[1][2], "+56911111111")
        self.assertNotIn("Alvaro", {fila[0] for fila in estudiantes + invitados})

    def test_excel_de_votos_indica_el_proyecto_de_cada_persona(self):
        consultoria = self.libro("/api/auditoria/votos/consultoria/")
        por_correo = {fila[1]: fila for fila in consultoria[1:]}
        self.assertEqual(por_correo["ana@example.invalid"][2], "Estudiante")
        self.assertEqual(por_correo["ana@example.invalid"][3], "Portal Integrado")
        self.assertEqual(por_correo["luis@example.invalid"][3], "Sin voto")
        self.assertNotIn(self.auditor.correo, por_correo)
        self.assertNotIn(self.staff.correo, por_correo)
        especialidad = self.libro("/api/auditoria/votos/especialidad/")
        self.assertTrue(all(fila[3] == "Sin voto" for fila in especialidad[1:]))

    def test_el_auditor_no_puede_votar(self):
        self.auditor.validado = True
        self.auditor.save(update_fields=["validado"])
        with self.assertRaises(ErrorVotacion) as error:
            registrar_voto(cuenta_id=self.auditor.pk, evento_id=self.consultoria.pk, proyecto_id=self.portal.pk, clave=uuid4())
        self.assertEqual(error.exception.codigo, "NOT_ENABLED")
        self.assertFalse(Voto.objects.filter(cuenta=self.auditor).exists())
