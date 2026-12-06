from django.db import IntegrityError, transaction
from django.utils import timezone

from .modelos_contenidos import Publicacion
from .models import Cuenta, Evento, Proyecto, Voto


class ErrorVotacion(Exception):
    def __init__(self, codigo, mensaje, estado):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.estado = estado


def recibo_voto(voto):
    return {
        "vote_id": str(voto.pk),
        "event_id": str(voto.evento_id),
        "vote_status": "registered",
        "registered_at": voto.registrado_en.isoformat().replace("+00:00", "Z"),
    }


def _resolver_previo(voto, proyecto_id, clave):
    if voto.clave_idempotencia != clave:
        raise ErrorVotacion("ALREADY_VOTED", "Ya existe una participación registrada para este evento.", 409)
    if voto.proyecto_id != proyecto_id:
        raise ErrorVotacion("IDEMPOTENCY_CONFLICT", "La clave ya fue utilizada con otro proyecto.", 409)
    return voto, False


def registrar_voto(*, cuenta_id, evento_id, proyecto_id, clave):
    # Orden fijo: cuenta, evento, proyecto. Las escrituras
    # normales de Admin también toman bloqueos de fila hasta terminar su transacción.
    with transaction.atomic():
        # No se cambia la clave de la cuenta: NO KEY UPDATE serializa votos y
        # cambios de rol/actividad sin bloquear las FK de auditoría del Admin.
        cuenta = Cuenta.objects.select_for_update(no_key=True).filter(pk=cuenta_id).first()
        if not cuenta or not cuenta.is_active:
            raise ErrorVotacion("AUTH_REQUIRED", "Se requiere una sesión válida.", 401)
        if cuenta.es_auditor:
            raise ErrorVotacion("NOT_ENABLED", "Las cuentas de auditoría no participan en la votación.", 403)
        evento = Evento.objects.select_for_update().filter(pk=evento_id, estado_publicacion=Publicacion.PUBLICADO).first()
        if evento is None:
            raise ErrorVotacion("NOT_FOUND", "El evento no existe.", 404)
        previo = Voto.objects.filter(cuenta=cuenta, evento=evento).first()
        if previo:
            return _resolver_previo(previo, proyecto_id, clave)

        if not cuenta.validado:
            raise ErrorVotacion("NOT_ENABLED", "La cuenta aún no ha sido validada para votar.", 403)

        if evento.estado_votacion(timezone.now()) != "open":
            raise ErrorVotacion("EVENT_CLOSED", "La votación no está abierta.", 409)
        proyecto = Proyecto.objects.select_for_update().filter(pk=proyecto_id, evento=evento, estado_publicacion=Publicacion.PUBLICADO).first()
        if proyecto is None:
            raise ErrorVotacion("NOT_FOUND", "El proyecto no existe en este evento.", 404)
        if not proyecto.es_elegible:
            raise ErrorVotacion("PROJECT_NOT_ELIGIBLE", "El proyecto no es elegible para recibir votos.", 422)
        # El bloqueo del proyecto pudo esperar a una edición: comprobar de nuevo
        # el reloj después de adquirir TODOS los bloqueos, nunca usar hora del cliente.
        ahora = timezone.now()
        if evento.estado_votacion(ahora) != "open":
            raise ErrorVotacion("EVENT_CLOSED", "La votación no está abierta.", 409)
        try:
            with transaction.atomic():
                voto = Voto.objects.create(cuenta=cuenta, evento=evento, proyecto=proyecto, clave_idempotencia=clave, registrado_en=ahora, tipo_votante=cuenta.rol)
        except IntegrityError as error:
            # Solo transformar la colisión conocida; otros fallos se propagan y
            # revierten la operación completa. El savepoint mantiene usable la TX.
            if getattr(getattr(error.__cause__, "diag", None), "constraint_name", None) != "unique_vote_per_event_account":
                raise
            return _resolver_previo(Voto.objects.get(cuenta=cuenta, evento=evento), proyecto_id, clave)
    return voto, True
