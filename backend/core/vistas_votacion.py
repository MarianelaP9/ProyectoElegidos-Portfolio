from functools import wraps
from uuid import UUID

from django.http import Http404, JsonResponse

from .models import Evento, Voto
from .modelos_contenidos import Publicacion
from .servicios_votacion import ErrorVotacion, recibo_voto, registrar_voto
from .views import errores_api, exigir_json, respuesta_error, respuesta_sin_cache, solo_metodo


def api_votacion(metodo):
    def decorar(vista):
        @solo_metodo(metodo)
        @errores_api
        @wraps(vista)
        def responder(request, *args, **kwargs):
            try:
                if not request.user.is_authenticated:
                    return respuesta_error("AUTH_REQUIRED", "Se requiere una sesión válida.", 401)
                if metodo == "GET" and (request.GET or request.body):
                    return respuesta_error("INVALID_REQUEST", "La consulta solo admite el identificador del evento en la ruta.", 400)
                try:
                    kwargs["event_id"] = UUID(str(kwargs["event_id"]))
                except ValueError:
                    raise Http404
                return vista(request, *args, **kwargs)
            except ErrorVotacion as error:
                return respuesta_error(error.codigo, error.mensaje, error.estado)

        return responder

    return decorar


@api_votacion("POST")
def votar(request, event_id):
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    if request.GET or set(cuerpo) != {"project_id"}:
        return respuesta_error("INVALID_REQUEST", "La solicitud solo admite project_id.", 400)
    try:
        if not isinstance(cuerpo["project_id"], str):
            raise ValueError
        proyecto_id = UUID(cuerpo["project_id"])
        clave = UUID(request.headers.get("Idempotency-Key", ""))
    except (ValueError, TypeError, AttributeError):
        return respuesta_error("INVALID_REQUEST", "project_id e Idempotency-Key deben ser UUID válidos.", 400)
    voto, creado = registrar_voto(cuenta_id=request.user.pk, evento_id=event_id, proyecto_id=proyecto_id, clave=clave)
    return respuesta_sin_cache(recibo_voto(voto), estado=201 if creado else 200)


@api_votacion("GET")
def participacion(request, event_id):
    evento = Evento.objects.filter(pk=event_id, estado_publicacion=Publicacion.PUBLICADO).first()
    if evento is None:
        raise Http404
    voto = Voto.objects.filter(evento=evento, cuenta=request.user).first()
    return respuesta_sin_cache({
        "event_id": str(evento.pk),
        "participation_status": "voted" if voto else "not_voted",
        "has_voted": voto is not None,
        "vote": recibo_voto(voto) if voto else None,
    })


@api_votacion('GET')
def papeleta(request, event_id):
    from .servicios_papeleta import datos_papeleta, eventos_papeleta
    return respuesta_sin_cache(datos_papeleta(request.user, eventos_papeleta(event_id)))


@api_votacion('POST')
def votar_papeleta(request, event_id):
    from .servicios_papeleta import registrar_papeleta
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    if request.GET:
        return respuesta_error('INVALID_REQUEST', 'La solicitud solo admite las elecciones de la papeleta.', 400)
    try:
        if any(not isinstance(valor, str) for valor in cuerpo.values()):
            raise ValueError
        seleccion = {categoria: UUID(valor) for categoria, valor in cuerpo.items()}
        clave = UUID(request.headers.get('Idempotency-Key', ''))
    except (ValueError, TypeError, AttributeError):
        return respuesta_error('INVALID_REQUEST', 'Las selecciones y la clave de envío deben ser UUID válidos.', 400)
    datos, creado = registrar_papeleta(cuenta_id=request.user.pk, evento_id=event_id, seleccion=seleccion, clave=clave)
    return respuesta_sin_cache(datos, estado=201 if creado else 200)
