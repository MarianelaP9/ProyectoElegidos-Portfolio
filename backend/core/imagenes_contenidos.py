from io import BytesIO
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage, storages
from django.http import FileResponse, Http404
from PIL import Image, ImageOps


MAX_BYTES = 5 * 1024 * 1024
MAX_LADO = 4000
EXTENSIONES = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
TIPOS = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


class AlmacenContenido(FileSystemStorage):
    def url(self, name):
        raise NotImplementedError("Las imágenes de contenidos se sirven mediante vistas con permisos")


def almacen_contenido():
    return storages["contenido_privado"]


def sanear_imagen(archivo):
    if archivo.size > MAX_BYTES:
        raise ValidationError("La imagen debe pesar como máximo 5 MiB.")
    try:
        archivo.seek(0)
        with Image.open(archivo, formats=list(EXTENSIONES)) as imagen:
            formato = imagen.format
            if max(imagen.size) > MAX_LADO:
                raise ValidationError("La imagen debe medir como máximo 4000 píxeles por lado.")
            if getattr(imagen, "is_animated", False):
                raise ValidationError("Sube una imagen estática en formato JPEG, PNG o WebP.")
            imagen = ImageOps.exif_transpose(imagen)
            tiene_alpha = "A" in imagen.getbands() or "transparency" in imagen.info
            modo = "RGBA" if formato != "JPEG" and tiene_alpha else "RGB"
            limpia = imagen.convert(modo)
            limpia.info.clear()
            salida = BytesIO()
            limpia.save(salida, format=formato)
            if salida.tell() > MAX_BYTES:
                raise ValidationError("La imagen procesada supera 5 MiB. Reduce su tamaño.")
            return ContentFile(salida.getvalue(), name=f"{uuid4().hex}.{EXTENSIONES[formato]}")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ValidationError("Sube un archivo JPEG, PNG o WebP válido.") from error
    finally:
        archivo.seek(0)


def responder_imagen(imagen):
    if not imagen:
        raise Http404
    tipo = TIPOS.get(imagen.name.rsplit(".", 1)[-1])
    if not tipo:
        raise Http404
    try:
        archivo = imagen.open("rb")
    except FileNotFoundError as error:
        raise Http404 from error
    respuesta = FileResponse(archivo, content_type=tipo)
    respuesta["Cache-Control"] = "no-store"
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta
