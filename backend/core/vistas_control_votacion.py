from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, JsonResponse
from django.utils import timezone

from .modelos_contenidos import Evento
from .servicios_control_votacion import controlar_votacion, eventos_controlables, puede_controlar_votacion
from .servicios_papeleta import categoria_evento
from .views import errores_api, exigir_json, respuesta_error, respuesta_sin_cache, solo_metodo


def _exigir_control(metodo):
    def decorador(vista):
        @solo_metodo(metodo)
        @errores_api
        def responder(request, *args, **kwargs):
            if not puede_controlar_votacion(request.user):
                return respuesta_error("VOTING_CONTROL_FORBIDDEN", "Esta sección es solo para administradores y auditores.", 403)
            return vista(request, *args, **kwargs)
        return responder
    return decorador


@_exigir_control("GET")
def lista(request):
    if request.GET or request.body:
        return respuesta_error("INVALID_REQUEST", "La consulta no admite parámetros.", 400)
    ahora = timezone.now()
    datos = []
    for evento in eventos_controlables():
        categoria = categoria_evento(evento.titulo)
        datos.append({
            "event_id": str(evento.pk),
            "title": evento.titulo,
            "category": categoria,
            "control": evento.control_votacion,
            "voting_status": evento.estado_votacion(ahora),
            "voting_opens_at": evento.votacion_abre.isoformat(),
            "voting_closes_at": evento.votacion_cierra.isoformat(),
            "timezone": evento.zona_horaria,
        })
    return respuesta_sin_cache({"events": datos})

@_exigir_control("POST")
def cambiar(request, event_id):
    if not puede_controlar_votacion(request.user):
        return respuesta_error("VOTING_CONTROL_FORBIDDEN", "Esta sección es solo para administradores y auditores.", 403)
    try:
        event_id = UUID(str(event_id))
    except ValueError:
        raise Http404
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse) or set(cuerpo) != {"action"}:
        return respuesta_error("INVALID_REQUEST", "La solicitud debe indicar action: open o close.", 400)
    try:
        evento = controlar_votacion(evento_id=event_id, accion=cuerpo["action"], actor=request.user)
    except Evento.DoesNotExist:
        raise Http404
    except PermissionDenied:
        return respuesta_error("VOTING_CONTROL_FORBIDDEN", "Esta sección es solo para administradores y auditores.", 403)
    except ValidationError as error:
        return respuesta_error("INVALID_VOTING_CONTROL", error.messages[0], 409)
    return respuesta_sin_cache({"event_id": str(evento.pk), "control": evento.control_votacion, "voting_status": evento.estado_votacion(timezone.now())})
