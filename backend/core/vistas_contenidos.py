import re
from functools import wraps
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.paginator import EmptyPage, Paginator
from django.db import transaction
from django.db.models import OuterRef, Q, Subquery
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from .imagenes_contenidos import responder_imagen
from .modelos_contenidos import Evento, ImagenProyecto, Noticia, Proyecto, Publicacion, Stand
from .views import errores_api, fecha_iso, respuesta_error, respuesta_sin_cache, solo_metodo
from .servicios_resultados import autorizado_resultados, calcular_conteos, datos_resultados, resultados_publicables


PAGINACION = ("page", "page_size")
ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


def consulta(*parametros):
    def decorar(vista):
        @solo_metodo("GET")
        @wraps(vista)
        def responder(request, *args, **kwargs):
            try:
                if request.body or any(
                    clave not in parametros or len(valores) != 1
                    for clave, valores in request.GET.lists()
                ):
                    raise ValidationError("Envía solo los parámetros admitidos, una vez y sin cuerpo.")
                return vista(request, *args, **kwargs)
            except ValidationError as error:
                return respuesta_error("INVALID_REQUEST", error.messages[0], 400)
            except EmptyPage:
                return respuesta_error("PAGE_NOT_FOUND", "La página solicitada no existe.", 404)
            except Http404:
                return respuesta_error("NOT_FOUND", "El recurso solicitado no está disponible.", 404)

        return responder

    return decorar


def como_uuid(valor):
    try:
        identificador = UUID(valor)
    except ValueError:
        return None
    return identificador if str(identificador) == valor else None


def filtro_id(valor):
    if not ID.fullmatch(valor):
        raise ValidationError("El identificador del filtro no es válido.")
    return como_uuid(valor)


def entero_positivo(request, campo, defecto):
    valor = request.GET.get(campo, str(defecto))
    try:
        numero = int(valor) if re.fullmatch(r"[0-9]+", valor) else 0
    except ValueError:
        numero = 0
    if numero < 1:
        raise ValidationError(f"{campo} debe ser un entero positivo.")
    return numero


def pagina(request, registros, serializar):
    numero = entero_positivo(request, "page", 1)
    tamano = entero_positivo(request, "page_size", 20)
    if tamano > 100:
        raise ValidationError("page_size debe estar entre 1 y 100.")
    resultado = Paginator(registros, tamano).page(numero)

    def url_pagina(destino):
        query = request.GET.copy()
        query["page"] = destino
        return f"{request.path}?{query.urlencode()}"

    return JsonResponse({
        "count": resultado.paginator.count,
        "next": url_pagina(resultado.next_page_number()) if resultado.has_next() else None,
        "previous": url_pagina(resultado.previous_page_number()) if resultado.has_previous() else None,
        "results": [serializar(objeto) for objeto in resultado],
    })


def eventos_publicados():
    return Evento.objects.filter(estado_publicacion=Publicacion.PUBLICADO)


def evento_publicado(event_id):
    return get_object_or_404(eventos_publicados(), pk=como_uuid(event_id))


def proyectos_publicados(evento):
    portada = ImagenProyecto.objects.filter(proyecto=OuterRef("pk"), autorizada=True).values("pk")[:1]
    return evento.proyectos.filter(estado_publicacion=Publicacion.PUBLICADO).annotate(portada_id=Subquery(portada))


def proyecto_publicado(event_id, project_id):
    return get_object_or_404(
        proyectos_publicados(evento_publicado(event_id)).select_related("stand"), pk=como_uuid(project_id),
    )


def noticias_publicadas():
    return Noticia.objects.filter(
        estado_publicacion=Publicacion.PUBLICADO, publicada_en__lte=timezone.now(),
        evento__estado_publicacion=Publicacion.PUBLICADO,
    )


def datos_evento(evento, ahora):
    return {
        "event_id": str(evento.pk),
        "title": evento.titulo,
        "description": evento.descripcion,
        "academic_term_id": str(evento.periodo_academico_id),
        "publication_status": evento.estado_publicacion,
        "voting_status": evento.estado_votacion(ahora),
        "voting_opens_at": fecha_iso(evento.votacion_abre),
        "voting_closes_at": fecha_iso(evento.votacion_cierra),
        "timezone": evento.zona_horaria,
        "venue": evento.lugar or None,
        "results_visibility": "published" if evento.resultados_publicados or evento.public_vote else "private",
        "public_vote": evento.public_vote,
    }


def url_imagen_proyecto(pk):
    return reverse("contenido_imagen_proyecto", args=(pk,))


def datos_proyecto(proyecto):
    return {
        "project_id": str(proyecto.pk),
        "event_id": str(proyecto.evento_id),
        "title": proyecto.titulo,
        "summary": proyecto.resumen,
        "career_id": str(proyecto.carrera_id) if proyecto.carrera_id else None,
        "course_id": str(proyecto.ramo_id) if proyecto.ramo_id else None,
        "publication_status": proyecto.estado_publicacion,
        "is_eligible": proyecto.es_elegible,
        "cover_image_url": url_imagen_proyecto(proyecto.portada_id) if proyecto.portada_id else None,
    }


def datos_stand(stand):
    return {
        "stand_id": str(stand.pk),
        "event_id": str(stand.proyecto.evento_id),
        "project_id": str(stand.proyecto_id),
        "label": stand.nombre,
        "location": stand.ubicacion,
        "presentation_starts_at": fecha_iso(stand.presentacion_inicio),
        "presentation_ends_at": fecha_iso(stand.presentacion_fin),
    }


def datos_imagen(imagen):
    return {
        "image_id": str(imagen.pk),
        "url": url_imagen_proyecto(imagen.pk),
        "alt_text": imagen.texto_alternativo,
        "position": imagen.posicion,
    }


def datos_noticia(noticia):
    return {
        "news_id": str(noticia.pk),
        "event_id": str(noticia.evento_id),
        "title": noticia.titulo,
        "body": noticia.cuerpo,
        "published_at": fecha_iso(noticia.publicada_en),
        "image_url": reverse("contenido_imagen_noticia", args=(noticia.pk,))
        if noticia.imagen and noticia.imagen_autorizada else None,
    }


@consulta(*PAGINACION)
def eventos(request):
    ahora = timezone.now()
    return pagina(request, eventos_publicados(), lambda evento: datos_evento(evento, ahora))


@consulta()
def evento(request, event_id):
    return JsonResponse(datos_evento(evento_publicado(event_id), timezone.now()))


@consulta(*PAGINACION, "search", "career_id", "course_id", "is_eligible")
def proyectos(request, event_id):
    registros = proyectos_publicados(evento_publicado(event_id))
    if "search" in request.GET:
        texto = request.GET["search"].strip()
        if not 1 <= len(texto) <= 100:
            raise ValidationError("La búsqueda debe tener entre 1 y 100 caracteres.")
        registros = registros.filter(Q(titulo__icontains=texto) | Q(resumen__icontains=texto))
    for parametro, campo in (("career_id", "carrera_id"), ("course_id", "ramo_id")):
        if parametro in request.GET:
            identificador = filtro_id(request.GET[parametro])
            registros = registros.filter(**{campo: identificador}) if identificador else registros.none()
    if "is_eligible" in request.GET:
        valor = request.GET["is_eligible"]
        if valor not in ("true", "false"):
            raise ValidationError("is_eligible debe ser true o false.")
        registros = registros.filter(es_elegible=valor == "true")
    return pagina(request, registros, datos_proyecto)


@consulta()
def proyecto(request, event_id, project_id):
    registro = proyecto_publicado(event_id, project_id)
    stand = getattr(registro, "stand", None)
    datos = datos_proyecto(registro)
    datos.update({
        "description": registro.descripcion,
        "team_members": [
            {"display_name": nombre.strip()}
            for nombre in registro.integrantes_publicos.splitlines() if nombre.strip()
        ],
        "links": [
            {"label": enlace.etiqueta, "url": enlace.url, "link_type": enlace.tipo}
            for enlace in registro.enlaces.filter(autorizado=True)
        ],
        "images": [datos_imagen(imagen) for imagen in registro.imagenes.filter(autorizada=True)],
        "stand": datos_stand(stand) if stand else None,
    })
    return JsonResponse(datos)


@consulta(*PAGINACION)
def imagenes(request, event_id, project_id):
    registro = proyecto_publicado(event_id, project_id)
    return pagina(request, registro.imagenes.filter(autorizada=True), datos_imagen)


@consulta(*PAGINACION)
def noticias(request, event_id):
    registros = noticias_publicadas().filter(evento=evento_publicado(event_id))
    return pagina(request, registros, datos_noticia)


@consulta(*PAGINACION, "project_id")
def stands(request, event_id):
    registros = Stand.objects.select_related("proyecto").filter(
        proyecto__evento=evento_publicado(event_id), proyecto__estado_publicacion=Publicacion.PUBLICADO,
    )
    if "project_id" in request.GET:
        registros = registros.filter(proyecto_id=filtro_id(request.GET["project_id"]))
    return pagina(request, registros, datos_stand)


@consulta()
def imagen_proyecto(request, pk):
    registro = get_object_or_404(
        ImagenProyecto, pk=pk, autorizada=True,
        proyecto__estado_publicacion=Publicacion.PUBLICADO,
        proyecto__evento__estado_publicacion=Publicacion.PUBLICADO,
    )
    return responder_imagen(registro.imagen)


@consulta()
def imagen_noticia(request, pk):
    registro = get_object_or_404(noticias_publicadas(), pk=pk, imagen_autorizada=True)
    return responder_imagen(registro.imagen)

@errores_api
@consulta()
def resultados_publicos(request, event_id):
    with transaction.atomic():
        evento = get_object_or_404(Evento.objects.select_for_update(), pk=como_uuid(event_id), estado_publicacion=Publicacion.PUBLICADO)
        if not (evento.resultados_publicados or evento.public_vote):
            if not request.user.is_authenticated:
                return respuesta_error("AUTH_REQUIRED", "Se requiere una sesión válida.", 401)
            if not autorizado_resultados(request.user, evento):
                return respuesta_error("RESULTS_PRIVATE", "Los resultados aún no están disponibles para su cuenta.", 403)
        filas = calcular_conteos(evento, solo_publicados=evento.public_vote and not evento.resultados_publicados)
        if evento.resultados_publicados and not resultados_publicables(evento, filas):
            return respuesta_error("RESULTS_NOT_READY", "Los resultados no están listos para publicación.", 409)
        return respuesta_sin_cache(datos_resultados(evento, filas))
