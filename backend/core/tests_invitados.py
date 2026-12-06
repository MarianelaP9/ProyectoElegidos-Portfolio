from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from openpyxl import Workbook

from .importacion_invitados import importar_invitados, plantilla_invitados_bytes
from .servicios_auditoria import excel_estudiantes, excel_invitados
from .models import Cuenta


def planilla(filas, encabezados=("Nombre invitado", "Correo", "Teléfono (opcional)", "Institución")):
    libro = Workbook()
    hoja = libro.active
    hoja.append(encabezados)
    for fila in filas:
        hoja.append(fila)
    salida = BytesIO()
    libro.save(salida)
    return SimpleUploadedFile("invitados.xlsx", salida.getvalue())


class ImportacionInvitadosTests(TestCase):
    def setUp(self):
        self.actor = Cuenta.objects.create_superuser("admin@example.invalid", "ClaveSegura123", nombre_visible="Admin")

    def test_reimportar_agrega_solo_nuevos_y_conserva_los_existentes(self):
        primera = importar_invitados(planilla([("Ana", "ANA@example.org", None, "UA")]), actor=self.actor)
        self.assertEqual(len(primera["creados"]), 1)
        segunda = importar_invitados(planilla([
            ("Ana cambiada", "ana@example.org", "123", "Otra"),
            ("Beto", "beto@example.org", None, "UA"),
            ("Beto", "BETO@example.org", None, "UA"),
        ]), actor=self.actor)
        self.assertEqual((len(segunda["creados"]), segunda["omitidos"], segunda["duplicados_archivo"]), (1, 1, 1))
        self.assertEqual(Cuenta.objects.get(correo="ana@example.org").nombre_visible, "Ana")

    def test_conflicto_no_importa_parcialmente(self):
        Cuenta.objects.create_user("student@example.org", rol=Cuenta.Rol.ESTUDIANTE)
        with self.assertRaisesMessage(Exception, "no es de invitado"):
            importar_invitados(planilla([
                ("Nuevo", "nuevo@example.org", None, "UA"),
                ("Alumno", "student@example.org", None, "UA"),
            ]), actor=self.actor)
        self.assertFalse(Cuenta.objects.filter(correo="nuevo@example.org").exists())

    def test_api_no_expone_lista_a_usuario_comun(self):
        invitado = Cuenta.objects.create_user("invitado@example.org", rol=Cuenta.Rol.CLIENTE)
        self.client.force_login(invitado)
        self.assertEqual(self.client.get("/api/gestion-invitados/").status_code, 403)

    def test_auditor_puede_listar_y_subir_excel(self):
        auditor = Cuenta.objects.create_user("auditor@example.org", es_auditor=True)
        self.client.force_login(auditor)
        sesion = self.client.get("/api/auth/session/").json()
        self.assertTrue(sesion["user"]["can_manage_guests"])
        self.assertEqual(self.client.get("/api/gestion-invitados/").status_code, 200)
        respuesta = self.client.post("/api/gestion-invitados/importar/", {
            "archivo": planilla([("Ana", "ana@example.org", None, "UA")]),
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["created"], 1)

    def test_cuenta_auditora_inactiva_no_puede_gestionar(self):
        auditor = Cuenta.objects.create_user("inactivo@example.org", es_auditor=True, is_active=False)
        self.client.force_login(auditor)
        self.assertNotEqual(self.client.get("/api/gestion-invitados/").status_code, 200)

    def test_plantilla_descargable_se_puede_importar(self):
        contenido = plantilla_invitados_bytes()
        from openpyxl import load_workbook
        archivo = load_workbook(BytesIO(contenido))
        hoja = archivo.active
        hoja.append(("Nuevo", "nuevo@example.org", None, "UA"))
        salida = BytesIO()
        archivo.save(salida)
        resultado = importar_invitados(SimpleUploadedFile("plantilla.xlsx", salida.getvalue()), actor=self.actor)
        self.assertEqual(len(resultado["creados"]), 1)

    def test_exportacion_de_auditoria_se_puede_reimportar(self):
        Cuenta.objects.create_user("existente@example.org", nombre_visible="Existente", rol=Cuenta.Rol.CLIENTE, institucion="UA")
        respuesta = excel_invitados()
        resultado = importar_invitados(SimpleUploadedFile("auditoria.xlsx", respuesta.content), actor=self.actor)
        self.assertEqual((len(resultado["creados"]), resultado["omitidos"]), (0, 1))

    def test_exportacion_de_estudiantes_no_se_importa_como_invitados(self):
        with self.assertRaisesMessage(Exception, "Use la plantilla de invitados"):
            importar_invitados(SimpleUploadedFile("estudiantes.xlsx", excel_estudiantes().content), actor=self.actor)
