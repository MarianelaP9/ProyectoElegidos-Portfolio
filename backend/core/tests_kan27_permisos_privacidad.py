"""KAN-27: permisos de cuentas y contenidos, privacidad de medios y sesión."""

import logging
import secrets
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase, override_settings, tag
from django.urls import reverse
from django.utils import timezone

from .imagenes_contenidos import AlmacenContenido
from .modelos_contenidos import EnlaceProyecto, Evento, ImagenProyecto, Noticia, Proyecto, Publicacion, Stand
from .models import (
    Carrera, Cuenta, HabilitacionVotoEvento, PerfilAcademico, PeriodoAcademico,
    Ramo, RegistroRecuperacionCuenta, VentanaIntentosAcceso,
)
from .servicios_autenticacion import recuperar_acceso_manual
from .tests_contenidos import png


@tag("kan27")
@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PruebasPermisosPrivacidadKAN27(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.clave = secrets.token_urlsafe(30)
        cls.cuentas = {}
        for nombre, rol, staff in (
            ("estudiante", "student", False),
            ("cliente", "client", False),
            ("emprendedor", "entrepreneur", False),
            ("editor", "student", True),
            ("otro_editor", "student", True),
            ("staff", "student", True),
        ):
            cls.cuentas[nombre] = Cuenta.objects.create_user(
                correo=f"kan27-{nombre}@example.invalid", password=cls.clave,
                nombre_visible=f"Cuenta de prueba {nombre}", rol=rol, is_staff=staff,
            )
        cls.cuentas["admin"] = Cuenta.objects.create_superuser(
            correo="kan27-admin@example.invalid", password=cls.clave, nombre_visible="Administrador de prueba",
        )
        permisos = Permission.objects.filter(
            content_type__app_label="core", codename__in=("view_proyecto", "change_proyecto"),
        )
        for nombre in ("editor", "otro_editor"):
            cls.cuentas[nombre].user_permissions.set(permisos)
        cls.periodo = PeriodoAcademico.objects.create(codigo="KAN27", nombre="Período ficticio KAN-27")
        ahora = timezone.now()
        cls.evento = Evento.objects.create(
            periodo_academico=cls.periodo, titulo="Muestra pública ficticia", descripcion="Contenido público",
            estado_publicacion=Publicacion.PUBLICADO,
            votacion_abre=ahora - timedelta(hours=1), votacion_cierra=ahora + timedelta(hours=1),
        )
        cls.evento_privado = Evento.objects.create(
            periodo_academico=cls.periodo, titulo="MARCADOR_EVENTO_PRIVADO", descripcion="Descripción reservada",
            votacion_abre=ahora - timedelta(hours=1), votacion_cierra=ahora + timedelta(hours=1),
        )
        cls.publico = Proyecto.objects.create(
            evento=cls.evento, editor=cls.cuentas["editor"], titulo="Proyecto público ficticio",
            resumen="Resumen autorizado", descripcion="Descripción autorizada", estado_publicacion="published",
        )
        cls.propio = Proyecto.objects.create(
            evento=cls.evento, editor=cls.cuentas["editor"], titulo="MARCADOR_BORRADOR_PROPIO",
            resumen="Resumen pendiente", descripcion="Descripción pendiente",
        )
        cls.ajeno = Proyecto.objects.create(
            evento=cls.evento, editor=cls.cuentas["otro_editor"], titulo="MARCADOR_BORRADOR_AJENO",
            resumen="Resumen ajeno", descripcion="Contenido privado ajeno",
        )
        cls.oculto = Proyecto.objects.create(
            evento=cls.evento, titulo="MARCADOR_PROYECTO_OCULTO", resumen="Oculto", descripcion="Oculto",
            estado_publicacion="hidden", es_elegible=True,
        )
        cls.hijo_privado = Proyecto.objects.create(
            evento=cls.evento_privado, titulo="MARCADOR_HIJO_EVENTO_PRIVADO", resumen="Privado", descripcion="Privado",
            estado_publicacion="published",
        )

    def setUp(self):
        self.temporal = self.enterContext(TemporaryDirectory())
        estaticos = Path(self.temporal) / "estaticos"
        estaticos.mkdir()
        self.enterContext(override_settings(STATIC_ROOT=estaticos))
        almacen = AlmacenContenido(location=Path(self.temporal) / "imagenes")
        for modelo in (ImagenProyecto, Noticia):
            self.enterContext(patch.object(modelo._meta.get_field("imagen"), "storage", almacen))
        self.imagen_publica = self.crear_imagen(self.publico, True)
        self.imagen_pendiente = self.crear_imagen(self.publico, False)
        self.imagen_propia = self.crear_imagen(self.propio, False)
        self.imagen_ajena = self.crear_imagen(self.ajeno, False)
        EnlaceProyecto.objects.create(
            proyecto=self.publico, etiqueta="Demo autorizada", url="https://example.invalid/demo",
            tipo="demo", autorizado=True,
        )
        self.enlace_privado = EnlaceProyecto.objects.create(
            proyecto=self.publico, etiqueta="MARCADOR_ENLACE_PRIVADO",
            url="https://example.invalid/privado-reservado", tipo="real",
        )
        self.stand_privado = Stand.objects.create(
            proyecto=self.oculto, nombre="MARCADOR_STAND_PRIVADO", ubicacion="Ubicación reservada",
        )
        self.noticia = Noticia.objects.create(
            evento=self.evento, titulo="Noticia pública", cuerpo="Aviso autorizado", imagen=png(),
            imagen_autorizada=True, estado_publicacion="published",
        )
        self.noticia_privada = Noticia.objects.create(
            evento=self.evento, titulo="MARCADOR_NOTICIA_PRIVADA", cuerpo="Privado", imagen=png(),
            imagen_autorizada=True,
        )
        self.noticia_futura = Noticia.objects.create(
            evento=self.evento, titulo="MARCADOR_NOTICIA_FUTURA", cuerpo="Futuro", imagen=png(),
            imagen_autorizada=True, estado_publicacion="published", publicada_en=timezone.now() + timedelta(days=1),
        )

    def crear_imagen(self, proyecto, autorizada):
        return ImagenProyecto.objects.create(
            proyecto=proyecto, imagen=png(), autorizada=autorizada,
            texto_alternativo="Ilustración ficticia", posicion=0,
        )

    def cliente_para(self, nombre=None):
        cliente = Client(enforce_csrf_checks=True)
        if nombre:
            cuenta = self.cuentas[nombre]
            respuesta = self.post_json(cliente, "/api/auth/login/", {"login": cuenta.correo, "password": self.clave})
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(respuesta.json()["user"]["user_id"], str(cuenta.pk))
        return cliente

    def token(self, cliente):
        respuesta = cliente.get("/api/auth/csrf/")
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.json()["csrf_token"]

    def post_json(self, cliente, url, datos):
        return cliente.post(url, datos, content_type="application/json", HTTP_X_CSRFTOKEN=self.token(cliente))

    def datos_ficha(self, **extras):
        datos = {
            "titulo": "Título corregido por su editor", "resumen": "Resumen corregido",
            "descripcion": "Descripción revisada",
            "stand-TOTAL_FORMS": "0", "stand-INITIAL_FORMS": "0",
            "imagenes-TOTAL_FORMS": "0", "imagenes-INITIAL_FORMS": "0",
            "enlaces-TOTAL_FORMS": "0", "enlaces-INITIAL_FORMS": "0",
        }
        datos.update(extras)
        return datos

    def test_sesion_y_me_no_exponen_correo_clave_hash_ni_identificador_de_sesion(self):
        for nombre, cuenta in self.cuentas.items():
            with self.subTest(rol=nombre):
                cliente = self.cliente_para(nombre)
                for ruta in ("/api/auth/session/", "/api/me/"):
                    respuesta = cliente.get(ruta, {"user_id": str(self.cuentas["otro_editor"].pk)})
                    self.assertEqual(respuesta.status_code, 200)
                    datos = respuesta.json()
                    usuario = datos["user"] if "user" in datos else datos
                    self.assertEqual(usuario["user_id"], str(cuenta.pk))
                    for secreto in (cuenta.correo, cuenta.password, self.clave, cliente.session.session_key):
                        self.assertNotContains(respuesta, secreto)
                    self.assertIn("no-store", respuesta["Cache-Control"])

    def test_login_rechaza_campos_para_suplantar_identidad_rol_o_privilegios(self):
        cuenta = self.cuentas["estudiante"]
        cliente = self.cliente_para()
        for campo, valor in (
            ("user_id", str(self.cuentas["admin"].pk)), ("is_staff", True), ("role", "client"),
        ):
            with self.subTest(campo=campo):
                respuesta = self.post_json(cliente, "/api/auth/login/", {
                    "login": cuenta.correo, "password": self.clave, campo: valor,
                })
                self.assertEqual((respuesta.status_code, respuesta.json()["error"]["code"]), (400, "INVALID_REQUEST"))
                self.assertEqual(cliente.get("/api/auth/session/").json()["session_status"], "anonymous")
        cuenta.refresh_from_db()
        self.assertFalse(cuenta.is_staff)
        self.assertEqual(cuenta.rol, "student")

    def test_inicio_y_cierre_de_sesion_no_crean_habilitacion_aunque_sea_administrador(self):
        for nombre in self.cuentas:
            with self.subTest(rol=nombre):
                cliente = self.cliente_para(nombre)
                respuesta = self.post_json(cliente, "/api/auth/logout/", {})
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(cliente.get("/api/me/").status_code, 401)
        self.assertFalse(HabilitacionVotoEvento.objects.exists())

    def test_no_staff_y_anonimo_no_entran_al_admin(self):
        for nombre in (None, "estudiante", "cliente", "emprendedor"):
            with self.subTest(rol=nombre):
                cliente = self.cliente_para(nombre)
                for ruta in ("admin:index", "admin:core_cuenta_changelist", "admin:core_proyecto_changelist"):
                    respuesta = cliente.get(reverse(ruta))
                    self.assertEqual(respuesta.status_code, 302)
                    self.assertIn("/admin/login/", respuesta["Location"])

    def test_staff_sin_permisos_y_editor_no_leen_ni_modifican_cuentas_o_auditoria(self):
        for nombre in ("staff", "editor"):
            cliente = self.cliente_para(nombre)
            for modelo in ("cuenta", "perfilacademico", "registrorecuperacioncuenta", "revisionduplicado", "ventanaintentosacceso"):
                with self.subTest(rol=nombre, modelo=modelo):
                    self.assertEqual(cliente.get(reverse(f"admin:core_{modelo}_changelist")).status_code, 403)
            ruta = reverse("admin:core_cuenta_change", args=[self.cuentas["admin"].pk])
            self.assertEqual(cliente.get(ruta).status_code, 403)
            respuesta = cliente.post(ruta, {"is_superuser": "on"}, HTTP_X_CSRFTOKEN=self.token(cliente))
            self.assertEqual(respuesta.status_code, 403)

    def test_editor_no_edita_ficha_ajena_ni_consulta_sus_imagenes_privadas(self):
        cliente = self.cliente_para("editor")
        antes = Proyecto.objects.values().get(pk=self.ajeno.pk)
        ruta = reverse("admin:core_proyecto_change", args=[self.ajeno.pk])
        respuesta = cliente.post(ruta, self.datos_ficha(), HTTP_X_CSRFTOKEN=self.token(cliente))
        self.assertIn(respuesta.status_code, (302, 403, 404))
        self.assertEqual(Proyecto.objects.values().get(pk=self.ajeno.pk), antes)
        self.assertEqual(cliente.get(reverse("admin:core_proyecto_previsualizar", args=[self.ajeno.pk])).status_code, 404)
        self.assertEqual(cliente.get(reverse("admin:core_proyecto_imagen_privada", args=[self.ajeno.pk, self.imagen_ajena.pk])).status_code, 404)
        propia = reverse("admin:core_proyecto_imagen_privada", args=[self.propio.pk, self.imagen_ajena.pk])
        self.assertEqual(cliente.get(propia).status_code, 404)

    def test_editor_guarda_su_borrador_con_csrf_sin_apropiarse_de_campos_reservados(self):
        cliente = self.cliente_para("editor")
        ruta = reverse("admin:core_proyecto_change", args=[self.propio.pk])
        datos = self.datos_ficha(
            estado_publicacion="published", es_elegible="on", editor=str(self.cuentas["otro_editor"].pk),
            evento=str(self.evento_privado.pk),
        )
        sin_csrf = cliente.post(ruta, datos)
        self.assertEqual(sin_csrf.status_code, 403)
        self.propio.refresh_from_db()
        self.assertEqual(self.propio.titulo, "MARCADOR_BORRADOR_PROPIO")
        respuesta = cliente.post(ruta, datos, HTTP_X_CSRFTOKEN=self.token(cliente))
        self.assertEqual(respuesta.status_code, 302)
        self.propio.refresh_from_db()
        self.assertEqual(self.propio.titulo, datos["titulo"])
        self.assertEqual(self.propio.editor_id, self.cuentas["editor"].pk)
        self.assertEqual(self.propio.evento_id, self.evento.pk)
        self.assertEqual(self.propio.estado_publicacion, "draft")
        self.assertFalse(self.propio.es_elegible)

    def test_editor_no_modifica_una_ficha_publicada_y_la_revocacion_se_aplica_a_su_sesion(self):
        cliente = self.cliente_para("editor")
        ruta_publica = reverse("admin:core_proyecto_change", args=[self.publico.pk])
        respuesta = cliente.post(ruta_publica, self.datos_ficha(), HTTP_X_CSRFTOKEN=self.token(cliente))
        self.assertEqual(respuesta.status_code, 403)
        self.publico.refresh_from_db()
        self.assertEqual(self.publico.titulo, "Proyecto público ficticio")
        propia = reverse("admin:core_proyecto_previsualizar", args=[self.propio.pk])
        self.assertEqual(cliente.get(propia).status_code, 200)
        self.cuentas["editor"].user_permissions.clear()
        self.assertEqual(cliente.get(propia).status_code, 403)

    def test_desactivar_cuenta_invalida_el_acceso_en_una_sesion_ya_abierta(self):
        cliente = self.cliente_para("editor")
        Cuenta.objects.filter(pk=self.cuentas["editor"].pk).update(is_active=False)
        self.assertEqual(cliente.get("/api/auth/session/").json()["session_status"], "anonymous")
        self.assertEqual(cliente.get("/api/me/").status_code, 401)
        self.assertEqual(cliente.get(reverse("admin:index")).status_code, 302)

    def test_id_de_imagen_ajena_en_formset_no_permite_modificarla(self):
        cliente = self.cliente_para("editor")
        antes = ImagenProyecto.objects.values().get(pk=self.imagen_ajena.pk)
        datos = self.datos_ficha(**{
            "imagenes-TOTAL_FORMS": "1", "imagenes-INITIAL_FORMS": "1",
            "imagenes-0-id": str(self.imagen_ajena.pk),
            "imagenes-0-texto_alternativo": "Intento de sobrescribir material ajeno",
            "imagenes-0-posicion": "9", "imagenes-0-autorizada": "on",
        })
        respuesta = cliente.post(
            reverse("admin:core_proyecto_change", args=[self.propio.pk]), datos,
            HTTP_X_CSRFTOKEN=self.token(cliente),
        )
        self.assertIn(respuesta.status_code, (200, 302, 403))
        self.assertEqual(ImagenProyecto.objects.values().get(pk=self.imagen_ajena.pk), antes)
        self.assertEqual(ImagenProyecto.objects.filter(proyecto=self.propio).count(), 1)

    def test_roles_sin_permiso_no_recuperan_cuentas_ni_generan_registros(self):
        cuenta = self.cuentas["estudiante"]
        clave_antes = cuenta.password
        nueva = secrets.token_urlsafe(32)
        for nombre in ("estudiante", "cliente", "emprendedor", "editor", "otro_editor", "staff"):
            with self.subTest(rol=nombre), self.assertRaises(PermissionDenied):
                recuperar_acceso_manual(
                    cuenta=cuenta, actor=self.cuentas[nombre], nueva_clave=nueva,
                    motivo="Intento de prueba sin permiso", identidad_verificada=True,
                )
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.password, clave_antes)
        self.assertFalse(RegistroRecuperacionCuenta.objects.exists())

    def test_servicio_de_recuperacion_conserva_perfil_habilitacion_y_revoca_ambas_sesiones(self):
        cuenta = self.cuentas["estudiante"]
        primera = self.cliente_para("estudiante")
        segunda = self.cliente_para("estudiante")
        carrera = Carrera.objects.create(codigo="QA-KAN27", nombre="Carrera ficticia de prueba")
        ramo = Ramo.objects.create(
            carrera=carrera, periodo_academico=self.periodo, codigo="RAMO-QA-KAN27", nombre="Ramo ficticio",
        )
        perfil = PerfilAcademico.objects.create(
            cuenta=cuenta, carrera=carrera, ramo=ramo, periodo_academico=self.periodo,
            estado="confirmed", confirmado_en=timezone.now(),
        )
        habilitacion = HabilitacionVotoEvento.objects.create(
            cuenta=cuenta, evento_id=str(self.evento.pk), esta_habilitada=False,
        )
        perfil_antes = PerfilAcademico.objects.values().get(pk=perfil.pk)
        habilitacion_antes = HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk)
        nueva = secrets.token_urlsafe(32)
        registro = recuperar_acceso_manual(
            cuenta=cuenta, actor=self.cuentas["admin"], nueva_clave=nueva,
            motivo="Recuperación ficticia autorizada", identidad_verificada=True, ip="192.0.2.27",
        )
        for cliente in (primera, segunda):
            self.assertEqual(cliente.get("/api/auth/session/").json()["session_status"], "anonymous")
            self.assertEqual(cliente.get("/api/me/").status_code, 401)
        self.assertEqual(PerfilAcademico.objects.values().get(pk=perfil.pk), perfil_antes)
        self.assertEqual(HabilitacionVotoEvento.objects.values().get(pk=habilitacion.pk), habilitacion_antes)
        self.assertEqual(registro.cuenta_id, cuenta.pk)
        self.assertNotIn("192.0.2.27", registro.huella_ip)
        cliente = self.cliente_para()
        anterior = self.post_json(cliente, "/api/auth/login/", {"login": cuenta.correo, "password": self.clave})
        self.assertEqual(anterior.status_code, 401)
        actual = self.post_json(cliente, "/api/auth/login/", {"login": cuenta.correo, "password": nueva})
        self.assertEqual(actual.status_code, 200)
        self.assertEqual(actual.json()["user"]["user_id"], str(cuenta.pk))

    def test_api_publica_no_amplia_la_visibilidad_para_un_usuario_privilegiado(self):
        rutas = (
            reverse("contenido_eventos"), reverse("contenido_evento", args=[self.evento.pk]),
            reverse("contenido_proyectos", args=[self.evento.pk]),
            reverse("contenido_proyecto", args=[self.evento.pk, self.publico.pk]),
            reverse("contenido_imagenes", args=[self.evento.pk, self.publico.pk]),
            reverse("contenido_noticias", args=[self.evento.pk]), reverse("contenido_stands", args=[self.evento.pk]),
        )
        base = {ruta: self.cliente_para().get(ruta).json() for ruta in rutas}
        marcadores = [p.titulo for p in (self.propio, self.ajeno, self.oculto, self.hijo_privado)] + [
            self.evento_privado.titulo, self.enlace_privado.url, self.enlace_privado.etiqueta,
            str(self.imagen_pendiente.pk), self.stand_privado.nombre,
            self.noticia_privada.titulo, self.noticia_futura.titulo, self.clave,
        ]
        marcadores += [valor for cuenta in self.cuentas.values() for valor in (cuenta.correo, str(cuenta.pk), cuenta.password)]
        for nombre in (None, *self.cuentas):
            cliente = self.cliente_para(nombre)
            for ruta in rutas:
                with self.subTest(rol=nombre, ruta=ruta):
                    respuesta = cliente.get(ruta)
                    self.assertEqual(respuesta.status_code, 200)
                    self.assertEqual(respuesta.json(), base[ruta])
                    for marcador in marcadores:
                        self.assertNotContains(respuesta, marcador)

    def test_borradores_ocultos_y_evento_privado_responden_igual_que_un_id_inexistente(self):
        inexistente = reverse("contenido_proyecto", args=[self.evento.pk, uuid4()])
        esperado = self.cliente_para().get(inexistente).json()
        for nombre in (None, "editor", "admin"):
            cliente = self.cliente_para(nombre)
            for proyecto in (self.propio, self.ajeno, self.oculto, self.hijo_privado):
                with self.subTest(rol=nombre, proyecto=proyecto.pk):
                    for ruta in ("contenido_proyecto", "contenido_imagenes"):
                        respuesta = cliente.get(reverse(ruta, args=[proyecto.evento_id, proyecto.pk]))
                        self.assertEqual(respuesta.status_code, 404)
                        self.assertEqual(respuesta.json(), esperado)

    def test_metodos_de_escritura_no_modifican_contenidos_por_la_api_publica(self):
        ruta = reverse("contenido_proyecto", args=[self.evento.pk, self.publico.pk])
        antes = Proyecto.objects.values().get(pk=self.publico.pk)
        for nombre in (None, "editor", "admin"):
            cliente = self.cliente_para(nombre)
            for metodo in ("post", "put", "patch", "delete"):
                with self.subTest(rol=nombre, metodo=metodo):
                    respuesta = getattr(cliente, metodo)(
                        ruta, '{"title":"Cambio no autorizado"}', content_type="application/json",
                        HTTP_X_CSRFTOKEN=self.token(cliente),
                    )
                    self.assertEqual((respuesta.status_code, respuesta.json()["error"]["code"]), (405, "METHOD_NOT_ALLOWED"))
        self.assertEqual(Proyecto.objects.values().get(pk=self.publico.pk), antes)

    def test_imagen_publica_deja_de_ser_accesible_al_revocar_autorizacion_o_publicacion(self):
        ruta = reverse("contenido_imagen_proyecto", args=[self.imagen_publica.pk])
        cliente = self.cliente_para()
        respuesta = cliente.get(ruta)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Cache-Control"], "no-store")
        self.assertEqual(respuesta["X-Content-Type-Options"], "nosniff")
        self.assertTrue(b"".join(respuesta.streaming_content))
        ImagenProyecto.objects.filter(pk=self.imagen_publica.pk).update(autorizada=False)
        self.assertEqual(cliente.get(ruta).status_code, 404)
        ImagenProyecto.objects.filter(pk=self.imagen_publica.pk).update(autorizada=True)
        Proyecto.objects.filter(pk=self.publico.pk).update(estado_publicacion="hidden")
        self.assertEqual(cliente.get(ruta).status_code, 404)
        Proyecto.objects.filter(pk=self.publico.pk).update(estado_publicacion="published")
        Evento.objects.filter(pk=self.evento.pk).update(estado_publicacion="hidden")
        self.assertEqual(cliente.get(ruta).status_code, 404)

    def test_noticias_no_publicadas_y_futuras_no_exponen_imagen_por_url_directa(self):
        for nombre in (None, "editor", "admin"):
            cliente = self.cliente_para(nombre)
            for noticia in (self.noticia_privada, self.noticia_futura):
                self.assertEqual(cliente.get(reverse("contenido_imagen_noticia", args=[noticia.pk])).status_code, 404)
        ruta = reverse("contenido_imagen_noticia", args=[self.noticia.pk])
        respuesta = self.cliente_para().get(ruta)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(b"".join(respuesta.streaming_content))
        Noticia.objects.filter(pk=self.noticia.pk).update(imagen_autorizada=False)
        self.assertEqual(self.cliente_para().get(ruta).status_code, 404)

    def test_logs_de_rechazos_no_incluyen_credenciales_cookies_ni_datos_del_borrador(self):
        cliente = self.cliente_para("editor")
        cookie = cliente.session.session_key
        clave_incorrecta = secrets.token_urlsafe(30)
        anonimo = self.cliente_para()
        with self.assertLogs("django", level=logging.WARNING) as captura:
            respuesta = self.post_json(anonimo, "/api/auth/login/", {
                "login": self.cuentas["cliente"].correo, "password": clave_incorrecta,
            })
            self.assertEqual(respuesta.status_code, 401)
            self.assertEqual(cliente.post("/api/auth/logout/", {}, content_type="application/json").status_code, 403)
            self.assertEqual(cliente.get(reverse("admin:core_proyecto_previsualizar", args=[self.ajeno.pk])).status_code, 404)
        logs = "\n".join(captura.output)
        self.assertIn("/api/auth/login/", logs)
        self.assertIn("/api/auth/logout/", logs)
        for secreto in (self.clave, clave_incorrecta, cookie, self.cuentas["cliente"].correo, self.ajeno.titulo):
            self.assertNotIn(secreto, logs)
        ventana = VentanaIntentosAcceso.objects.get(intentos__gt=0)
        self.assertNotIn(self.cuentas["cliente"].correo, ventana.clave)
        self.assertFalse(RegistroRecuperacionCuenta.objects.exists())
