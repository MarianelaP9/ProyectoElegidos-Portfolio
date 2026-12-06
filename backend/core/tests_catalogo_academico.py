import copy
import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from .catalogo_academico import leer_catalogo, validar_catalogo
from .models import Carrera, Cuenta, HabilitacionVotoEvento, PeriodoAcademico, PerfilAcademico, Ramo


class PruebasDatosCatalogo(SimpleTestCase):
    def test_referencia_cotejable_y_casillas_distintas_del_mismo_nombre(self):
        catalogo = leer_catalogo()
        ramos = {ramo["code"]: ramo for ramo in catalogo["courses"]}
        self.assertEqual(catalogo["career"]["name"], "Ingeniería Civil Informática")
        self.assertEqual(len(ramos), 61)
        self.assertEqual(ramos["ICI25-S06-02"]["name"], "Desarrollo de Aplicaciones Web")
        self.assertEqual(ramos["ICI25-S08-05"]["name"], "Consultoría Informática")
        self.assertEqual(ramos["ICI25-S02-05"]["name"], ramos["ICI25-S03-05"]["name"])
        self.assertEqual(catalogo["coverage"]["selection_basis"], "student_declaration")
        self.assertIs(catalogo["coverage"]["verifies_enrollment"], False)

    def test_datos_sin_procedencia_o_relacion_valida_se_rechazan(self):
        original = leer_catalogo()
        modificaciones = [
            ("sin URL", lambda c: c["sources"]["ua_malla_diurna_2025"].pop("url")),
            (
                "dominio parecido",
                lambda c: c["sources"]["ua_malla_diurna_2025"].update(
                    url="https://academia.example.test.ejemplo.invalid/malla.pdf"
                ),
            ),
            ("sin fecha", lambda c: c["sources"]["ua_malla_diurna_2025"].pop("consulted_on")),
            ("fecha inválida", lambda c: c["sources"]["ua_malla_diurna_2025"].update(consulted_on="2026-02-30")),
            ("sin plan", lambda c: c["coverage"].pop("plan_reference")),
            ("sin omisiones", lambda c: c["coverage"].update(exclusions=[])),
            ("fuente inválida", lambda c: c["career"].update(source_id=[])),
            ("otra carrera", lambda c: c["courses"][0].update(career_code="OTRA")),
            ("otro plan", lambda c: c["courses"][0].update(source_id="ua_carrera")),
            ("sin página", lambda c: c["courses"][0].pop("source_page")),
            ("semestre inválido", lambda c: c["courses"][0].update(curricular_semester=True)),
            ("código repetido", lambda c: c["courses"].append(copy.deepcopy(c["courses"][0]))),
            ("matrícula verificada", lambda c: c["coverage"].update(verifies_enrollment=True)),
        ]
        for nombre, modificar in modificaciones:
            with self.subTest(nombre):
                catalogo = copy.deepcopy(original)
                modificar(catalogo)
                with self.assertRaises(ValueError):
                    validar_catalogo(catalogo)

    def test_json_con_claves_repetidas_no_se_interpreta_silenciosamente(self):
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "repetido.json"
            ruta.write_text('{"schema_version": 1, "schema_version": 2}', encoding="utf-8")
            with self.assertRaisesMessage(ValueError, "repite la clave"):
                leer_catalogo(ruta)


class PruebasCargaCatalogo(TestCase):
    def setUp(self):
        self.catalogo = leer_catalogo()

    def ejecutar(self, **opciones):
        salida = StringIO()
        argumentos = {"periodo": "2026-2", "nombre_periodo": "Segundo semestre 2026"}
        argumentos.update(opciones)
        call_command("cargar_catalogo_academico", stdout=salida, **argumentos)
        return salida.getvalue()

    def test_carga_en_base_vacia_conserva_relacion_y_nombres(self):
        salida = self.ejecutar()
        carrera = Carrera.objects.get(codigo="UA-ICI-PROV")
        periodo = PeriodoAcademico.objects.get(codigo="2026-2")
        self.assertEqual(Carrera.objects.count(), 1)
        self.assertEqual(Ramo.objects.filter(carrera=carrera, periodo_academico=periodo).count(), 61)
        self.assertEqual(Ramo.objects.get(codigo="ICI25-S06-02").nombre, "Desarrollo de Aplicaciones Web")
        self.assertIn("61 nuevos, 0 existentes", salida)
        self.assertIn("no acredita matrícula", salida)
        self.assertEqual(Cuenta.objects.count(), 0)
        self.assertEqual(HabilitacionVotoEvento.objects.count(), 0)

    def test_endpoint_ramos_acepta_filtros_de_carrera_periodo_y_paginacion(self):
        self.ejecutar()
        carrera = Carrera.objects.get(codigo="UA-ICI-PROV")
        periodo = PeriodoAcademico.objects.get(codigo="2026-2")
        cuenta = Cuenta.objects.create_user(
            correo="catalogo-endpoint@example.invalid",
            nombre_visible="Prueba de catálogo",
        )
        self.client.force_login(cuenta)

        respuesta = self.client.get(
            "/api/courses/",
            {
                "career_id": str(carrera.pk),
                "academic_term_id": str(periodo.pk),
                "page_size": "1",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo["count"], 61)
        self.assertEqual(len(cuerpo["results"]), 1)
        self.assertEqual(cuerpo["results"][0]["career_id"], str(carrera.pk))
        self.assertEqual(cuerpo["results"][0]["academic_term_id"], str(periodo.pk))

    def test_repeticion_y_reordenacion_conservan_ids_estados_y_perfil(self):
        self.ejecutar()
        carrera = Carrera.objects.get()
        periodo = PeriodoAcademico.objects.get()
        ramo = Ramo.objects.get(codigo="ICI25-S06-02")
        cuenta = Cuenta.objects.create_user(correo="catalogo@example.invalid", nombre_visible="Prueba de catálogo")
        perfil = PerfilAcademico.objects.create(
            cuenta=cuenta, periodo_academico=periodo, carrera=carrera, ramo=ramo,
            estado="confirmed", confirmado_en=timezone.now(),
        )
        habilitacion = HabilitacionVotoEvento.objects.create(
            cuenta=cuenta, evento_id="evento-prueba-kan9", esta_habilitada=False
        )
        ids_antes = dict(Ramo.objects.values_list("codigo", "pk"))
        perfil_antes = PerfilAcademico.objects.values().get(pk=perfil.pk)
        carrera.esta_activa = False
        carrera.save(update_fields=["esta_activa"])
        ramo.esta_activo = False
        ramo.save(update_fields=["esta_activo"])
        periodo.esta_activo = False
        periodo.save(update_fields=["esta_activo"])

        self.catalogo["courses"].reverse()
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "reordenado.json"
            ruta.write_text(json.dumps(self.catalogo, ensure_ascii=False), encoding="utf-8")
            salida = self.ejecutar(archivo=str(ruta))

        carrera.refresh_from_db()
        ramo.refresh_from_db()
        periodo.refresh_from_db()
        habilitacion.refresh_from_db()
        self.assertEqual(dict(Ramo.objects.values_list("codigo", "pk")), ids_antes)
        self.assertEqual(PerfilAcademico.objects.values().get(pk=perfil.pk), perfil_antes)
        self.assertFalse(carrera.esta_activa)
        self.assertFalse(ramo.esta_activo)
        self.assertFalse(periodo.esta_activo)
        self.assertFalse(habilitacion.esta_habilitada)
        self.assertEqual(Carrera.objects.get().pk, carrera.pk)
        self.assertIn("0 nuevos, 61 existentes", salida)

    def test_simulacion_no_emite_escrituras_ni_crea_el_periodo(self):
        with CaptureQueriesContext(connection) as consultas:
            salida = self.ejecutar(simular=True)
        escrituras = [
            c["sql"] for c in consultas
            if c["sql"].lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE"}
        ]
        self.assertEqual(escrituras, [])
        self.assertEqual(PeriodoAcademico.objects.count(), 0)
        self.assertEqual(Carrera.objects.count(), 0)
        self.assertEqual(Ramo.objects.count(), 0)
        self.assertIn("SIMULACIÓN: sin escrituras", salida)
        self.assertIn("61 nuevos, 0 existentes", salida)

    def test_periodo_nuevo_exige_nombre_y_existente_no_se_renombra(self):
        with self.assertRaisesMessage(CommandError, "--nombre-periodo"):
            self.ejecutar(nombre_periodo=None)
        self.assertEqual(Carrera.objects.count(), 0)
        periodo = PeriodoAcademico.objects.create(codigo="2026-2", nombre="Nombre acordado")
        self.ejecutar()
        periodo.refresh_from_db()
        self.assertEqual(periodo.nombre, "Nombre acordado")

    def test_catalogo_se_puede_cargar_en_otro_periodo_sin_alterar_el_anterior(self):
        self.ejecutar()
        ids_antes = set(Ramo.objects.values_list("pk", flat=True))
        self.ejecutar(periodo="2027-1", nombre_periodo="Primer semestre 2027")
        self.assertEqual(Carrera.objects.count(), 1)
        self.assertEqual(PeriodoAcademico.objects.count(), 2)
        self.assertEqual(Ramo.objects.count(), 122)
        self.assertTrue(ids_antes.issubset(set(Ramo.objects.values_list("pk", flat=True))))

    def test_conflicto_de_carrera_revierte_la_creacion_del_periodo(self):
        carrera = Carrera.objects.create(codigo="UA-ICI-PROV", nombre="Nombre previo diferente")
        with self.assertRaisesMessage(CommandError, "nombre existente difiere"):
            self.ejecutar()
        carrera.refresh_from_db()
        self.assertEqual(carrera.nombre, "Nombre previo diferente")
        self.assertFalse(PeriodoAcademico.objects.exists())
        self.assertFalse(Ramo.objects.exists())

    def test_conflicto_en_ultimo_ramo_revierte_todas_las_altas_previas(self):
        carrera = Carrera.objects.create(codigo="UA-ICI-PROV", nombre=self.catalogo["career"]["name"])
        periodo = PeriodoAcademico.objects.create(codigo="2026-2", nombre="Segundo semestre 2026")
        previo = Ramo.objects.create(
            codigo=self.catalogo["courses"][-1]["code"], nombre="Nombre distinto previamente guardado",
            carrera=carrera, periodo_academico=periodo,
        )
        with self.assertRaisesMessage(CommandError, "nombre existente difiere"):
            self.ejecutar()
        self.assertEqual(list(Ramo.objects.values_list("pk", flat=True)), [previo.pk])

    def test_archivo_invalido_no_deja_carga_parcial(self):
        self.catalogo["courses"][-1]["career_code"] = "OTRA"
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "invalido.json"
            ruta.write_text(json.dumps(self.catalogo), encoding="utf-8")
            with self.assertRaisesMessage(CommandError, "no pertenece"):
                self.ejecutar(archivo=str(ruta))
        self.assertFalse(PeriodoAcademico.objects.exists())
        self.assertFalse(Carrera.objects.exists())
        self.assertFalse(Ramo.objects.exists())
