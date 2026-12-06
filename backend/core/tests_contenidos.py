from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image, PngImagePlugin

from .imagenes_contenidos import AlmacenContenido, MAX_BYTES
from .modelos_contenidos import EnlaceProyecto, Evento, ImagenProyecto, Noticia, Proyecto, Publicacion, Stand
from .models import Carrera, Cuenta, PeriodoAcademico, Ramo


def png(nombre="original.png"):
    salida = BytesIO()
    metadatos = PngImagePlugin.PngInfo()
    metadatos.add_text("Comment", "dato privado de prueba")
    Image.new("RGB", (12, 8), "navy").save(salida, format="PNG", pnginfo=metadatos)
    return SimpleUploadedFile(nombre, salida.getvalue())


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PruebasContenidos(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ahora = timezone.now()
        cls.periodo = PeriodoAcademico.objects.create(codigo="DEMO", nombre="Período de prueba")
        cls.carrera = Carrera.objects.create(codigo="CAR", nombre="Carrera de prueba")
        cls.ramo = Ramo.objects.create(
            carrera=cls.carrera, periodo_academico=cls.periodo, codigo="RAMO", nombre="Ramo de prueba",
        )
        cls.evento = cls.crear_evento("Evento de prueba")
        cls.otro_evento = cls.crear_evento("Otro evento")
        cls.evento_oculto = cls.crear_evento("Evento oculto", Publicacion.OCULTO)
        cls.editor = Cuenta.objects.create_user("editor@example.org", is_staff=True, nombre_visible="Editor")
        cls.editor.user_permissions.add(*Permission.objects.filter(codename__in=("view_proyecto", "change_proyecto")))
        cls.admin = Cuenta.objects.create_superuser("admin@example.org", nombre_visible="Operador")
        cls.proyecto = cls.crear_proyecto("Alfa", Publicacion.PUBLICADO, es_elegible=True, ramo=cls.ramo, carrera=cls.carrera)
        cls.crear_proyecto("Beta", Publicacion.PUBLICADO)
        cls.borrador = cls.crear_proyecto("Mi borrador", editor=cls.editor)
        cls.ajeno = cls.crear_proyecto("Borrador ajeno")
        cls.oculto = cls.crear_proyecto("Proyecto oculto", Publicacion.OCULTO)

    @classmethod
    def crear_evento(cls, titulo, estado=Publicacion.PUBLICADO):
        return Evento.objects.create(
            titulo=titulo, descripcion="Descripción ficticia", periodo_academico=cls.periodo,
            estado_publicacion=estado, votacion_abre=cls.ahora - timedelta(hours=1),
            votacion_cierra=cls.ahora + timedelta(hours=1),
        )

    @classmethod
    def crear_proyecto(cls, titulo, estado=Publicacion.BORRADOR, **campos):
        return Proyecto.objects.create(
            evento=cls.evento, titulo=titulo, resumen="Resumen ficticio", descripcion="Descripción ficticia",
            estado_publicacion=estado, **campos,
        )

    def setUp(self):
        carpeta = self.enterContext(TemporaryDirectory())
        almacenamiento = AlmacenContenido(location=carpeta)
        for modelo in (ImagenProyecto, Noticia):
            self.enterContext(patch.object(modelo._meta.get_field("imagen"), "storage", almacenamiento))

    def imagen(self, proyecto, posicion=0, autorizada=True):
        return ImagenProyecto.objects.create(
            proyecto=proyecto, imagen=png("privado.png"), posicion=posicion,
            texto_alternativo=f"Imagen {posicion}", autorizada=autorizada,
        )

    def test_ventana_votacion_y_restricciones_en_base(self):
        self.assertEqual(self.evento.estado_votacion(self.evento.votacion_abre - timedelta(seconds=1)), "scheduled")
        self.assertEqual(self.evento.estado_votacion(self.evento.votacion_abre), "open")
        self.assertEqual(self.evento.estado_votacion(self.evento.votacion_cierra), "closed")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Evento.objects.filter(pk=self.evento.pk).update(votacion_cierra=self.evento.votacion_abre)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Stand.objects.create(proyecto=self.proyecto, nombre="Stand 03", ubicacion="Sector A",
                                 presentacion_inicio=self.ahora)
        self.proyecto.refresh_from_db()
        self.assertTrue(self.proyecto.es_elegible)
        self.proyecto.estado_publicacion = Publicacion.OCULTO
        self.proyecto.save(update_fields=["estado_publicacion"])
        self.proyecto.refresh_from_db()
        self.assertTrue(self.proyecto.es_elegible)

    def test_eventos_catalogo_filtros_paginacion_y_errores(self):
        eventos = self.client.get(reverse("contenido_eventos")).json()["results"]
        self.assertEqual({evento["event_id"] for evento in eventos}, {str(self.evento.pk), str(self.otro_evento.pk)})
        evento = self.client.get(reverse("contenido_evento", args=[self.evento.pk])).json()
        self.assertEqual(evento["voting_status"], "open")
        self.assertEqual(evento["results_visibility"], "private")
        url = reverse("contenido_proyectos", args=[self.evento.pk])
        pagina = self.client.get(url, {"page_size": 1}).json()
        self.assertEqual(pagina["count"], 2)
        self.assertEqual(pagina["results"][0]["title"], "Alfa")
        self.assertEqual(pagina["results"][0]["cover_image_url"], None)
        self.assertEqual(self.client.get(pagina["next"]).json()["results"][0]["title"], "Beta")
        filtrado = self.client.get(url, {"search": "aLFa", "course_id": self.ramo.pk,
                                        "career_id": self.carrera.pk, "is_eligible": "true"}).json()
        self.assertEqual(filtrado["count"], 1)
        self.assertEqual(self.client.get(url, {"course_id": "no_existe"}).json()["results"], [])
        self.assertEqual(self.client.get(url, {"is_eligible": "false"}).json()["count"], 1)
        for consulta in ("?page=0", "?page_size=101", "?search=", "?page=1&page=2", "?category=demo"):
            respuesta = self.client.get(url + consulta)
            self.assertEqual((respuesta.status_code, respuesta.json()["error"]["code"]), (400, "INVALID_REQUEST"))
        self.assertEqual(self.client.get(url, {"page": 3}).json()["error"]["code"], "PAGE_NOT_FOUND")
        self.assertEqual(self.client.post(url).status_code, 405)

    def test_ficha_publica_solo_serializa_material_autorizado_y_en_orden(self):
        self.imagen(self.proyecto, 2)
        portada = self.imagen(self.proyecto, 1)
        privada = self.imagen(self.proyecto, 0, autorizada=False)
        EnlaceProyecto.objects.create(proyecto=self.proyecto, etiqueta="Demo", url="https://example.org/demo",
                                     tipo="demo", autorizado=True)
        EnlaceProyecto.objects.create(proyecto=self.proyecto, etiqueta="Privado", url="https://example.org/privado",
                                     tipo="real")
        stand = Stand.objects.create(proyecto=self.proyecto, nombre="Stand de prueba", ubicacion="Sector de prueba")
        url = reverse("contenido_proyecto", args=[self.evento.pk, self.proyecto.pk])
        respuesta = self.client.get(url)
        datos = respuesta.json()
        self.assertEqual(datos["stand"]["stand_id"], str(stand.pk))
        self.assertIsNone(datos["stand"]["presentation_starts_at"])
        self.assertEqual([img["position"] for img in datos["images"]], [1, 2])
        self.assertEqual(datos["cover_image_url"], reverse("contenido_imagen_proyecto", args=[portada.pk]))
        self.assertEqual(datos["links"], [{"label": "Demo", "url": "https://example.org/demo", "link_type": "demo"}])
        self.assertNotIn("editor", datos)
        self.assertNotIn("vote_count", datos)
        self.assertNotContains(respuesta, str(privada.pk))
        self.assertNotContains(respuesta, "https://example.org/privado")
        self.assertEqual(self.client.get(reverse("contenido_imagenes", args=[self.evento.pk, self.proyecto.pk]))
                         .json()["count"], 2)

    def test_ocultos_borradores_y_proyectos_de_otro_evento_devuelven_el_mismo_404(self):
        for evento, proyecto in ((self.evento, self.borrador), (self.evento, self.oculto), (self.otro_evento, self.proyecto)):
            for ruta in ("contenido_proyecto", "contenido_imagenes"):
                respuesta = self.client.get(reverse(ruta, args=[evento.pk, proyecto.pk]))
                self.assertEqual((respuesta.status_code, respuesta.json()["error"]["code"]), (404, "NOT_FOUND"))
        self.assertEqual(self.client.get(reverse("contenido_proyectos", args=[self.otro_evento.pk])).json()["results"], [])
        self.assertEqual(self.client.get(reverse("contenido_proyectos", args=[self.evento_oculto.pk])).status_code, 404)
        Stand.objects.create(proyecto=self.oculto, nombre="Oculto", ubicacion="Privada")
        self.assertEqual(self.client.get(reverse("contenido_stands", args=[self.evento.pk])).json()["results"], [])

    def test_noticias_y_sus_archivos_requieren_fecha_y_publicacion(self):
        visible = Noticia.objects.create(evento=self.evento, titulo="Aviso", cuerpo="Contenido", imagen=png(),
                                         imagen_autorizada=True, estado_publicacion=Publicacion.PUBLICADO)
        futura = Noticia.objects.create(evento=self.evento, titulo="Futura", cuerpo="Contenido", imagen=png(),
                                        imagen_autorizada=True, estado_publicacion=Publicacion.PUBLICADO,
                                        publicada_en=self.ahora + timedelta(days=1))
        Noticia.objects.create(evento=self.evento, titulo="Borrador", cuerpo="Contenido")
        noticias = self.client.get(reverse("contenido_noticias", args=[self.evento.pk])).json()["results"]
        self.assertEqual([noticia["title"] for noticia in noticias], ["Aviso"])
        self.assertTrue(noticias[0]["published_at"].endswith("Z"))
        self.assertEqual(self.client.get(reverse("contenido_imagen_noticia", args=[futura.pk])).status_code, 404)
        respuesta = self.client.get(noticias[0]["image_url"])
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(b"".join(respuesta.streaming_content))
        visible.imagen_autorizada = False
        visible.save(update_fields=["imagen_autorizada"])
        self.assertEqual(self.client.get(noticias[0]["image_url"]).status_code, 404)

    def test_archivos_saneados_y_ocultacion_directa(self):
        imagen = self.imagen(self.proyecto)
        self.assertRegex(imagen.imagen.name, r"^contenidos/[0-9a-f]{32}\.png$")
        url = reverse("contenido_imagen_proyecto", args=[imagen.pk])
        respuesta = self.client.get(url)
        self.assertEqual(respuesta["Content-Type"], "image/png")
        self.assertEqual(respuesta["Cache-Control"], "no-store")
        with Image.open(BytesIO(b"".join(respuesta.streaming_content))) as archivo:
            self.assertNotIn("Comment", archivo.info)
        Proyecto.objects.filter(pk=self.proyecto.pk).update(estado_publicacion=Publicacion.OCULTO)
        self.assertEqual(self.client.get(url).status_code, 404)
        Proyecto.objects.filter(pk=self.proyecto.pk).update(estado_publicacion=Publicacion.PUBLICADO)
        Evento.objects.filter(pk=self.evento.pk).update(estado_publicacion=Publicacion.OCULTO)
        self.assertEqual(self.client.get(url).status_code, 404)

    def datos_admin(self, proyecto, con_imagen=False):
        return {
            "titulo": proyecto.titulo, "resumen": "Resumen editado", "descripcion": proyecto.descripcion,
            "stand-TOTAL_FORMS": "0", "stand-INITIAL_FORMS": "0",
            "imagenes-TOTAL_FORMS": "1" if con_imagen else "0", "imagenes-INITIAL_FORMS": "0",
            "enlaces-TOTAL_FORMS": "0", "enlaces-INITIAL_FORMS": "0",
        }

    def test_editor_carga_solo_su_borrador_y_no_puede_publicar(self):
        self.client.force_login(self.editor)
        lista = self.client.get(reverse("admin:core_proyecto_changelist"))
        self.assertContains(lista, self.borrador.titulo)
        self.assertNotContains(lista, self.ajeno.titulo)
        self.assertEqual(self.client.get(reverse("admin:core_cuenta_changelist")).status_code, 403)
        self.assertEqual(self.client.get("/admin/core/habilitacionvotoevento/").status_code, 404)
        self.assertEqual(self.client.get(reverse("admin:core_proyecto_add")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:core_proyecto_previsualizar", args=[self.ajeno.pk])).status_code, 404)
        cambio = reverse("admin:core_proyecto_change", args=[self.borrador.pk])
        datos = self.datos_admin(self.borrador, con_imagen=True)
        datos.update({"imagenes-0-imagen": png(), "imagenes-0-texto_alternativo": "Imagen de prueba",
                      "imagenes-0-posicion": "1", "imagenes-0-autorizada": "on",
                      "estado_publicacion": "published", "es_elegible": "on"})
        respuesta = self.client.post(cambio, datos)
        self.assertEqual(respuesta.status_code, 302)
        self.borrador.refresh_from_db()
        imagen = self.borrador.imagenes.get()
        self.assertFalse(imagen.autorizada)
        self.assertFalse(self.borrador.es_elegible)
        self.assertEqual(self.borrador.estado_publicacion, Publicacion.BORRADOR)
        self.assertEqual(self.borrador.resumen, "Resumen editado")
        vista = self.client.get(reverse("admin:core_proyecto_previsualizar", args=[self.borrador.pk]))
        self.assertContains(vista, 'alt="Imagen de prueba"')
        privada = self.client.get(reverse("admin:core_proyecto_imagen_privada", args=[self.borrador.pk, imagen.pk]))
        self.assertEqual(privada.status_code, 200)
        self.assertTrue(b"".join(privada.streaming_content))
        self.assertEqual(self.client.get(reverse("contenido_imagen_proyecto", args=[imagen.pk])).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("admin:core_proyecto_previsualizar", args=[self.borrador.pk])).status_code, 302)

    def test_admin_rechaza_formato_y_tamano_con_mensaje(self):
        self.client.force_login(self.admin)
        cambio = reverse("admin:core_proyecto_change", args=[self.borrador.pk])
        for archivo, mensaje in (
            (SimpleUploadedFile("falso.png", b"esto no es una imagen"), "JPEG, PNG o WebP válido"),
            (SimpleUploadedFile("grande.png", b"x" * (MAX_BYTES + 1)), "como máximo 5 MiB"),
        ):
            datos = self.datos_admin(self.borrador, con_imagen=True)
            datos.update({"imagenes-0-imagen": archivo, "imagenes-0-texto_alternativo": "Prueba",
                          "imagenes-0-posicion": "1", "estado_publicacion": "draft"})
            self.assertContains(self.client.post(cambio, datos), mensaje)
        self.assertFalse(self.borrador.imagenes.exists())

    def test_admin_publica_y_editor_no_puede_modificar_publicada(self):
        self.client.force_login(self.admin)
        cambio = reverse("admin:core_proyecto_change", args=[self.borrador.pk])
        datos = self.datos_admin(self.borrador, con_imagen=True)
        datos.update({"estado_publicacion": "published", "editor": str(self.editor.pk),
                      "imagenes-0-imagen": png(), "imagenes-0-texto_alternativo": "Portada",
                      "imagenes-0-posicion": "0", "imagenes-0-autorizada": "on"})
        self.assertEqual(self.client.post(cambio, datos).status_code, 302)
        respuesta = self.client.get(reverse("contenido_proyecto", args=[self.evento.pk, self.borrador.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.json()["is_eligible"])
        self.assertEqual(len(respuesta.json()["images"]), 1)
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(cambio, {"titulo": "Cambio sin revisión"}).status_code, 403)

    def test_modelo_rechaza_archivo_invalido_aunque_se_use_fuera_del_admin(self):
        with self.assertRaisesMessage(ValidationError, "JPEG, PNG o WebP válido"):
            ImagenProyecto.objects.create(proyecto=self.proyecto, imagen=SimpleUploadedFile("falso.jpg", b"texto"),
                                          texto_alternativo="Prueba")
