import json
from uuid import UUID
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.core.paginator import Paginator

from .importacion_invitados import importar_invitados, plantilla_invitados_bytes
from .models import Cuenta, EnvioInvitacion
from .servicios_autenticacion import gestor_invitados_autorizado
from .servicios_correo import (
    ESPERA_REENVIO_MASIVO,
    con_ultimo_envio,
    correo_habilitado,
    enviar_invitacion,
    enviar_invitaciones_pendientes,
    invitados,
    sin_invitar,
    InvitadoYaIngresado,
)
from .views import ip_cliente, respuesta_error, respuesta_sin_cache, solo_metodo


def autorizado(request):
    if not request.user.is_authenticated or not request.user.is_active:
        return respuesta_error("AUTH_REQUIRED", "Se requiere una sesión válida.", 401)
    if not gestor_invitados_autorizado(request.user):
        return respuesta_error("FORBIDDEN", "No tiene permiso para gestionar invitados.", 403)
    return None


@solo_metodo("GET")
def lista(request):
    error = autorizado(request)
    if error:
        return error
    try:
        pagina = int(request.GET.get("page", "1"))
    except ValueError:
        return respuesta_error("INVALID_PAGE", "La página no es válida.", 400)
    if pagina < 1 or set(request.GET) - {"page"}:
        return respuesta_error("INVALID_PAGE", "La página no es válida.", 400)
    cuentas = con_ultimo_envio(invitados()).order_by("nombre_visible", "correo")
    paginador = Paginator(cuentas, 50)
    if pagina > paginador.num_pages:
        return respuesta_error("INVALID_PAGE", "La página no existe.", 404)
    resultado = paginador.page(pagina)
    return respuesta_sin_cache({
        "count": paginador.count, "page": pagina, "pages": paginador.num_pages,
        "email_enabled": correo_habilitado(),
        "server_time": timezone.now().isoformat(),
        "not_invited": sin_invitar().count(),
        "items": [{"id": str(c.pk), "name": c.nombre_visible, "email": c.correo, "phone": c.telefono,
                   "institution": c.institucion, "status": c.ultimo_estado or "pending",
                   "invited_at": c.ultimo_envio_en.isoformat() if c.ultimo_envio_en else None,
                   "resend_available_at": (c.ultimo_exito_en + ESPERA_REENVIO_MASIVO).isoformat() if c.ultimo_exito_en else None,
                   "active": c.is_active, "has_logged_in": c.has_logged_in} for c in resultado],
    })


@solo_metodo("POST")
def importar(request):
    error = autorizado(request)
    if error:
        return error
    archivo = request.FILES.get("archivo")
    if not archivo or not archivo.name.lower().endswith(".xlsx"):
        return respuesta_error("INVALID_FILE", "Seleccione un archivo Excel .xlsx.", 400)
    try:
        resultado = importar_invitados(archivo, actor=request.user, ip=request.META.get("REMOTE_ADDR"))
    except ValidationError as exc:
        return respuesta_error("INVALID_FILE", "La planilla contiene errores.", 422, {"archivo": exc.messages})
    return respuesta_sin_cache({"created": len(resultado["creados"]), "skipped": resultado["omitidos"], "duplicate_rows": resultado["duplicados_archivo"]})


@solo_metodo("GET")
def plantilla(request):
    error = autorizado(request)
    if error:
        return error
    respuesta = HttpResponse(plantilla_invitados_bytes(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    respuesta["Content-Disposition"] = 'attachment; filename="plantilla-invitados.xlsx"'
    respuesta["Cache-Control"] = "no-store"
    return respuesta


def _envio_no_disponible():
    return respuesta_error(
        "EMAIL_DISABLED",
        "El envío de correos no está configurado en el servidor.",
        409,
    )


@solo_metodo("POST")
def invitar(request, cuenta_id):
    """Envía (o reenvía) la invitación con una contraseña nueva a un invitado."""
    error = autorizado(request)
    if error:
        return error
    if not correo_habilitado():
        return _envio_no_disponible()
    cuenta = invitados().filter(pk=cuenta_id, is_active=True).first()
    if cuenta is None:
        return respuesta_error("NOT_FOUND", "El invitado no existe o su cuenta está deshabilitada.", 404)
    try:
        envio = enviar_invitacion(cuenta=cuenta, actor=request.user, ip=ip_cliente(request), reenvio_inmediato=True)
    except InvitadoYaIngresado:
        return respuesta_error("GUEST_ALREADY_LOGGED_IN", "El usuario ya hizo ingreso o está habilitado para votar. No necesita otra invitación.", 409)
    except Cuenta.DoesNotExist:
        return respuesta_error("NOT_FOUND", "El invitado no existe o su cuenta está deshabilitada.", 404)
    if envio.estado != EnvioInvitacion.Estado.ENVIADA:
        return respuesta_error(
            "EMAIL_FAILED",
            "No se pudo enviar la invitación. Intente nuevamente.",
            502,
        )
    return respuesta_sin_cache({"id": str(cuenta.pk), "status": envio.estado, "invited_at": envio.creado_en.isoformat()})


@solo_metodo("POST")
def invitar_pendientes(request):
    """Envía un lote disponible; exclude_ids evita repetir intentos en la misma operación."""
    error = autorizado(request)
    if error:
        return error
    if not correo_habilitado():
        return _envio_no_disponible()
    try:
        cuerpo = json.loads(request.body) if request.body and request.content_type == 'application/json' else {}
        excluir = cuerpo.get("exclude_ids", [])
        if not isinstance(excluir, list) or len(excluir) > 10000:
            raise ValueError
        excluir = [str(UUID(valor)) for valor in excluir]
    except (ValueError, TypeError, AttributeError):
        return respuesta_error("INVALID_REQUEST", "La lista de invitados no es válida.", 400)
    return respuesta_sin_cache(enviar_invitaciones_pendientes(actor=request.user, ip=ip_cliente(request), excluir=excluir))
