from datetime import datetime, timezone

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from .models import (
    Carrera,
    Cuenta,
    HabilitacionVotoEvento,
    PeriodoAcademico,
    PerfilAcademico,
    Ramo,
    RevisionDuplicado,
)


class PruebasCuenta(TestCase):
    def test_cuenta_es_el_usuario_configurado_en_django(self):
        self.assertEqual(settings.AUTH_USER_MODEL, "core.Cuenta")
        self.assertIs(get_user_model(), Cuenta)

    def test_contrasena_se_guarda_con_hash_y_autentica(self):
        cuenta = Cuenta.objects.create_user(
            correo="segura@example.com",
            password="clave-de-prueba",
            nombre_visible="Cuenta segura",
        )

        self.assertNotEqual(cuenta.password, "clave-de-prueba")
        self.assertTrue(cuenta.check_password("clave-de-prueba"))
        self.assertEqual(
            authenticate(correo="segura@example.com", password="clave-de-prueba"),
            cuenta,
        )

    def test_cuenta_tiene_id_estable_y_separa_admin_de_habilitacion(self):
        cuenta = Cuenta.objects.create_user(
            correo="  Persona@Example.COM ",
            password="correct-horse-battery-staple",
            nombre_visible="Persona de prueba",
            rol=Cuenta.Rol.ESTUDIANTE,
        )

        self.assertIsNotNone(cuenta.pk)
        self.assertEqual(cuenta.correo, "persona@example.com")
        self.assertFalse(cuenta.is_staff)
        self.assertFalse(
            HabilitacionVotoEvento.objects.filter(cuenta=cuenta).exists()
        )

        cuenta.is_staff = True
        cuenta.save(update_fields=["is_staff"])
        self.assertFalse(
            HabilitacionVotoEvento.objects.filter(cuenta=cuenta).exists()
        )

    def test_correo_normalizado_es_unico_en_la_base_de_datos(self):
        Cuenta.objects.create_user(
            correo="persona@example.com",
            password="password-1",
            nombre_visible="Primera cuenta",
        )

        with self.assertRaises(IntegrityError):
            Cuenta.objects.create_user(
                correo=" PERSONA@EXAMPLE.COM ",
                password="password-2",
                nombre_visible="Cuenta duplicada",
            )

    def test_indice_unico_rechaza_duplicado_directamente_en_la_base(self):
        with self.assertRaises(IntegrityError):
            Cuenta.objects.bulk_create(
                [
                    Cuenta(
                        correo="mismo@example.com",
                        nombre_visible="Primera cuenta",
                        password="!",
                    ),
                    Cuenta(
                        correo="mismo@example.com",
                        nombre_visible="Segunda cuenta",
                        password="!",
                    ),
                ]
            )

    def test_cambiar_rol_conserva_cuenta_y_relaciones_de_evento(self):
        cuenta = Cuenta.objects.create_user(
            correo="change@example.com",
            password="password-1",
            nombre_visible="Cuenta estable",
            rol=Cuenta.Rol.ESTUDIANTE,
        )
        habilitacion = HabilitacionVotoEvento.objects.create(
            cuenta=cuenta, evento_id="evt_2026_demo", esta_habilitada=True
        )
        cuenta_id = cuenta.pk

        cuenta.rol = Cuenta.Rol.EMPRENDEDOR
        cuenta.save(update_fields=["rol"])

        cuenta.refresh_from_db()
        self.assertEqual(cuenta.pk, cuenta_id)
        self.assertEqual(cuenta.rol, Cuenta.Rol.EMPRENDEDOR)
        self.assertEqual(
            HabilitacionVotoEvento.objects.get(pk=habilitacion.pk).cuenta_id,
            cuenta_id,
        )

    def test_correccion_de_perfil_no_cambia_la_cuenta(self):
        cuenta_id = Cuenta.objects.create_user(
            correo="correccion@example.com",
            password="password-1",
            nombre_visible="Cuenta corregible",
        ).pk

        cuenta = Cuenta.objects.get(pk=cuenta_id)
        periodo = PeriodoAcademico.objects.create(
            codigo="2026-2", nombre="Segundo semestre 2026"
        )
        carrera = Carrera.objects.create(codigo="ICI", nombre="Informática")
        ramo = Ramo.objects.create(
            carrera=carrera,
            periodo_academico=periodo,
            codigo="INF-101",
            nombre="Ramo de prueba",
        )
        perfil = PerfilAcademico.objects.create(
            cuenta=cuenta,
            periodo_academico=periodo,
            carrera=carrera,
            ramo=ramo,
        )

        perfil.carrera = carrera
        perfil.ramo = ramo
        perfil.save(update_fields=["carrera", "ramo"])

        self.assertEqual(perfil.cuenta_id, cuenta_id)
        self.assertEqual(Cuenta.objects.get(pk=cuenta_id).pk, cuenta_id)


class PruebasPerfilAcademico(TestCase):
    def setUp(self):
        self.cuenta = Cuenta.objects.create_user(
            correo="student@example.com",
            password="password-1",
            nombre_visible="Estudiante",
            rol=Cuenta.Rol.ESTUDIANTE,
        )
        self.periodo = PeriodoAcademico.objects.create(
            codigo="2026-2", nombre="Segundo semestre 2026"
        )
        self.carrera = Carrera.objects.create(codigo="ICI", nombre="Informática")
        self.ramo = Ramo.objects.create(
            carrera=self.carrera,
            periodo_academico=self.periodo,
            codigo="INF-101",
            nombre="Curso de prueba",
        )

    def test_un_perfil_por_cuenta_y_periodo(self):
        PerfilAcademico.objects.create(
            cuenta=self.cuenta,
            periodo_academico=self.periodo,
            carrera=self.carrera,
            ramo=self.ramo,
        )

        with self.assertRaises(IntegrityError):
            PerfilAcademico.objects.create(
                cuenta=self.cuenta,
                periodo_academico=self.periodo,
                carrera=self.carrera,
                ramo=self.ramo,
            )

    def test_perfil_confirmado_requiere_seleccion_academica(self):
        perfil = PerfilAcademico(
            cuenta=self.cuenta,
            periodo_academico=self.periodo,
            estado=PerfilAcademico.Estado.CONFIRMADO,
            confirmado_en=datetime.now(timezone.utc),
        )

        with self.assertRaises(ValidationError):
            perfil.full_clean()

    def test_perfil_confirmado_no_es_editable(self):
        perfil = PerfilAcademico.objects.create(
            cuenta=self.cuenta,
            periodo_academico=self.periodo,
            carrera=self.carrera,
            ramo=self.ramo,
            estado=PerfilAcademico.Estado.CONFIRMADO,
            confirmado_en=datetime.now(timezone.utc),
        )

        self.assertFalse(perfil.editable)


class PruebasHabilitacionVoto(TestCase):
    def test_habilitacion_es_unica_por_cuenta_y_evento(self):
        cuenta = Cuenta.objects.create_user(
            correo="voter@example.com",
            password="password-1",
            nombre_visible="Votante",
        )
        HabilitacionVotoEvento.objects.create(
            cuenta=cuenta, evento_id="evt_2026_demo", esta_habilitada=True
        )

        with self.assertRaises(IntegrityError):
            HabilitacionVotoEvento.objects.create(
                cuenta=cuenta, evento_id=" evt_2026_demo ", esta_habilitada=False
            )

    def test_identificador_de_evento_respeta_el_contrato_tecnico(self):
        cuenta = Cuenta.objects.create_user(
            correo="identificador@example.com",
            password="password-1",
            nombre_visible="Cuenta identificadora",
        )
        habilitacion = HabilitacionVotoEvento(
            cuenta=cuenta,
            evento_id="evento inválido",
            esta_habilitada=True,
        )

        with self.assertRaises(ValidationError):
            habilitacion.full_clean()


class PruebasPrivacidadCuenta(TestCase):
    def test_no_se_recoge_rut_y_la_contrasena_no_es_un_dato_publicable(self):
        nombres_de_campos = {campo.name for campo in Cuenta._meta.get_fields()}
        self.assertNotIn("rut", nombres_de_campos)
        self.assertNotIn("rut_normalizado", nombres_de_campos)

        cuenta = Cuenta.objects.create_user(
            correo="privacidad@example.com",
            password="clave-privada",
            nombre_visible="Cuenta privada",
        )
        self.assertNotEqual(str(cuenta), "clave-privada")
        self.assertNotEqual(cuenta.password, "clave-privada")


class PruebasRevisionDuplicados(TestCase):
    def test_pareja_de_revision_es_canonica_y_no_se_repite_invertida(self):
        primero = Cuenta.objects.create_user(
            correo="first@example.com",
            password="password-1",
            nombre_visible="Primera cuenta",
        )
        segundo = Cuenta.objects.create_user(
            correo="second@example.com",
            password="password-2",
            nombre_visible="Segunda cuenta",
        )

        revision = RevisionDuplicado.objects.create(
            cuenta_a=segundo,
            cuenta_b=primero,
            motivo="Coincidencia requiere revisión",
        )
        self.assertLess(revision.cuenta_a_id, revision.cuenta_b_id)

        with self.assertRaises(IntegrityError):
            RevisionDuplicado.objects.create(
                cuenta_a=primero,
                cuenta_b=segundo,
                motivo="Misma coincidencia invertida",
            )
