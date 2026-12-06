from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .modelos_contenidos import Evento, Publicacion
from .models import RegistroCambioEvento
from .servicios_papeleta import categoria_evento


def puede_controlar_votacion(cuenta):
    return bool(
        cuenta and cuenta.is_authenticated and cuenta.is_active
        and (cuenta.es_auditor or (
            cuenta.is_staff and (cuenta.is_superuser or cuenta.has_perm("core.change_evento"))
        ))
    )


def eventos_controlables():
    return [
        evento for evento in Evento.objects.filter(estado_publicacion=Publicacion.PUBLICADO).order_by("titulo", "id")
        if categoria_evento(evento.titulo)
    ]


@transaction.atomic
def controlar_votacion(*, evento_id, accion, actor):
    if not puede_controlar_votacion(actor):
        raise PermissionDenied
    evento = Evento.objects.select_for_update().get(pk=evento_id)
    if not categoria_evento(evento.titulo):
        raise ValidationError("Solo se puede controlar la votación de las convocatorias de la muestra.")
    if evento.estado_publicacion != Publicacion.PUBLICADO:
        raise ValidationError("Solo se puede controlar la votación de eventos publicados.")
    if accion == "open":
        nuevo = Evento.ControlVotacion.ABIERTO
    elif accion == "close":
        nuevo = Evento.ControlVotacion.CERRADO
    else:
        raise ValidationError("La acción debe ser open o close.")
    anterior = evento.control_votacion
    if anterior != nuevo:
        evento.control_votacion = nuevo
        evento.save(update_fields=["control_votacion"])
        RegistroCambioEvento.objects.create(
            evento=evento,
            actor=actor,
            cambios={"control_votacion": {"antes": anterior, "despues": nuevo}},
        )
    return evento
