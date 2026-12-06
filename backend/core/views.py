import json
from datetime import datetime
from functools import wraps

from django.conf import settings
from django.contrib.auth import authenticate, login as iniciar_sesion
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import logout as cerrar_sesion
from django.http import Http404, JsonResponse
from django.db import InterfaceError, OperationalError
from django.middleware.csrf import get_token
from django.utils import timezone

from .servicios_autenticacion import (
    confirmar_acceso_invitado,
    comprobar_limite_acceso,
    limpiar_fallos_acceso,
    permisos_de_cuenta,
    registrar_fallo_acceso,
)
from .models import normalizar_identificador
from .servicios_autenticacion import gestor_invitados_autorizado
from .servicios_control_votacion import puede_controlar_votacion


def respuesta_error(codigo, mensaje, estado, detalles=None, encabezados=None):
    cuerpo = {"error": {"code": codigo, "message": mensaje}}
    if detalles is not None:
        cuerpo["error"]["details"] = detalles
    respuesta = JsonResponse(cuerpo, status=estado)
    respuesta["Cache-Control"] = "no-store"
    for nombre, valor in (encabezados or {}).items():
        respuesta[nombre] = valor
    return respuesta


def respuesta_sin_cache(cuerpo, estado=200):
    respuesta = JsonResponse(cuerpo, status=estado)
    respuesta["Cache-Control"] = "no-store"
    respuesta["Pragma"] = "no-cache"
    return respuesta


def errores_api(vista):
    """Evita filtrar detalles internos en las APIs de voto y resultados."""
    @wraps(vista)
    def responder(*args, **kwargs):
        try:
            return vista(*args, **kwargs)
        except Http404:
            return respuesta_error("NOT_FOUND", "El recurso solicitado no está disponible.", 404)
        except (OperationalError, InterfaceError):
            return respuesta_error("SERVICE_UNAVAILABLE", "El servicio no está disponible temporalmente.", 503)
        except Exception:
            return respuesta_error("INTERNAL_ERROR", "No se pudo completar la solicitud.", 500)

    return responder


def solo_metodo(metodo):
    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if request.method != metodo:
                return respuesta_error(
                    "METHOD_NOT_ALLOWED",
                    "El método solicitado no está permitido.",
                    405,
                    encabezados={"Allow": metodo},
                )
            return vista(request, *args, **kwargs)

        return envoltura

    return decorador


def exigir_json(request):
    content_type = request.headers.get("Content-Type", "")
    if not content_type.lower().startswith("application/json"):
        return respuesta_error(
            "UNSUPPORTED_MEDIA_TYPE",
            "La solicitud debe usar Content-Type application/json.",
            415,
        )
    try:
        cuerpo = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return respuesta_error("INVALID_REQUEST", "El cuerpo JSON no es válido.", 400)
    if not isinstance(cuerpo, dict):
        return respuesta_error("INVALID_REQUEST", "El cuerpo JSON debe ser un objeto.", 400)
    return cuerpo


def fecha_iso(fecha: datetime | None):
    if fecha is None:
        return None
    fecha = timezone.localtime(fecha)
    return fecha.isoformat().replace("+00:00", "Z")


def usuario_publico(cuenta):
    return {
        "user_id": str(cuenta.pk),
        "display_name": cuenta.nombre_visible,
        "role": cuenta.rol,
        "is_staff": cuenta.is_staff,
        "is_auditor": cuenta.es_auditor,
        "can_manage_guests": gestor_invitados_autorizado(cuenta),
        "can_manage_voting": puede_controlar_votacion(cuenta),
    }


def sesion_publica(request):
    if not request.user.is_authenticated:
        return {
            "session_status": "anonymous",
            "expires_at": None,
            "user": None,
        }
    return {
        "session_status": "authenticated",
        "expires_at": fecha_iso(request.session.get_expiry_date()),
        "user": usuario_publico(request.user),
    }


def ip_cliente(request):
    return request.META.get("REMOTE_ADDR", "desconocida")


def fallo_csrf(request, reason=""):
    return respuesta_error(
        "CSRF_FAILED",
        "La solicitud no superó la validación de seguridad.",
        403,
    )


@solo_metodo("GET")
def csrf(request):
    return respuesta_sin_cache({"csrf_token": get_token(request)})


@solo_metodo("POST")
def login(request):
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    if set(cuerpo) != {"login", "password"}:
        return respuesta_error(
            "INVALID_REQUEST",
            "La solicitud de acceso contiene campos no permitidos.",
            400,
        )
    identificador = cuerpo["login"]
    clave = cuerpo["password"]
    if not isinstance(identificador, str) or not 1 <= len(identificador) <= 254:
        return respuesta_error("INVALID_REQUEST", "El identificador no es válido.", 400)
    if not isinstance(clave, str) or not 1 <= len(clave) <= 1024:
        return respuesta_error("INVALID_REQUEST", "La clave no es válida.", 400)

    identificador = normalizar_identificador(identificador)
    if not identificador:
        return respuesta_error("INVALID_REQUEST", "El identificador no es válido.", 400)
    ip = ip_cliente(request)
    permitido, espera = comprobar_limite_acceso(identificador, ip)
    if not permitido:
        return respuesta_error(
            "RATE_LIMITED",
            "Demasiados intentos. Intente nuevamente más tarde.",
            429,
            encabezados={"Retry-After": str(espera)},
        )

    cuenta = authenticate(request, correo=identificador, password=clave)
    if cuenta is None:
        registrar_fallo_acceso(identificador, ip)
        return respuesta_error(
            "INVALID_CREDENTIALS",
            "Las credenciales no son válidas.",
            401,
        )

    if not confirmar_acceso_invitado(cuenta, ip=ip):
        return respuesta_error("INVALID_CREDENTIALS", "Las credenciales no son válidas.", 401)

    limpiar_fallos_acceso(identificador, ip)
    iniciar_sesion(request, cuenta)
    request.session.set_expiry(settings.DURACION_ABSOLUTA_SESION)
    return respuesta_sin_cache(sesion_publica(request))


@solo_metodo("POST")
def logout(request):
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    if cuerpo != {}:
        return respuesta_error("INVALID_REQUEST", "El cierre de sesión no recibe campos.", 400)
    cerrar_sesion(request)
    return respuesta_sin_cache(sesion_publica(request))


@solo_metodo("GET")
def sesion(request):
    return respuesta_sin_cache(sesion_publica(request))


@solo_metodo("GET")
def yo(request):
    if not request.user.is_authenticated:
        return respuesta_error("AUTH_REQUIRED", "Se requiere una sesión válida.", 401)
    cuerpo = usuario_publico(request.user)
    cuerpo["permissions"] = permisos_de_cuenta(request.user)
    return respuesta_sin_cache(cuerpo)


@solo_metodo("POST")
def cambiar_clave(request):
    if not request.user.is_authenticated:
        return respuesta_error("AUTH_REQUIRED", "Se requiere una sesión válida.", 401)
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    if set(cuerpo) != {"current_password", "new_password"}:
        return respuesta_error("INVALID_REQUEST", "La solicitud contiene campos no permitidos.", 400)
    if not isinstance(cuerpo["current_password"], str) or not isinstance(cuerpo["new_password"], str):
        return respuesta_error("INVALID_REQUEST", "Las claves no son válidas.", 400)
    if not request.user.check_password(cuerpo["current_password"]):
        return respuesta_error("INVALID_CREDENTIALS", "Las credenciales no son válidas.", 401)
    try:
        validate_password(cuerpo["new_password"], user=request.user)
    except Exception:
        return respuesta_error("INVALID_PASSWORD", "La nueva clave no cumple las reglas de seguridad.", 400)
    request.user.set_password(cuerpo["new_password"])
    request.user.credencial_temporal_expira_en = None
    request.user.requiere_cambio_clave = False
    request.user.save(update_fields=["password", "credencial_temporal_expira_en", "requiere_cambio_clave"])
    update_session_auth_hash(request, request.user)
    return respuesta_sin_cache({"changed": True})
