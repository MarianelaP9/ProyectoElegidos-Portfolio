from django.conf import settings
from django.contrib.auth.password_validation import password_validators_help_texts
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.utils import translation

from .models import Carrera, PeriodoAcademico, Ramo
from .servicios_autenticacion import registrar_fallo_acceso
from .servicios_inscripcion import InscripcionForm, inscribir_participante, confirmar_inscripcion, CorreoInscripcionNoDisponible
from .servicios_inscripcion import ConfirmacionPendiente, reenviar_confirmacion, ReenvioConfirmacionBloqueado
from .views import errores_api, exigir_json, ip_cliente, respuesta_error, respuesta_sin_cache, solo_metodo


@errores_api
@solo_metodo("GET")
def opciones_inscripcion(request):
    with translation.override("es"):
        reglas = password_validators_help_texts()
    # Solo información del catálogo; no expone cuentas, perfiles ni eventos privados.
    return respuesta_sin_cache({
        "academic_terms": [
            {"academic_term_id": str(p.pk), "name": p.nombre}
            for p in PeriodoAcademico.objects.filter(esta_activo=True).order_by("-codigo")
        ],
        "careers": [
            {"career_id": str(c.pk), "name": c.nombre, "code": c.codigo, "is_active": True}
            for c in Carrera.objects.filter(esta_activa=True)
        ],
        "courses": [
            {"course_id": str(r.pk), "career_id": str(r.carrera_id), "academic_term_id": str(r.periodo_academico_id),
             "name": r.nombre, "code": r.codigo, "is_active": True}
            for r in Ramo.objects.filter(esta_activo=True, carrera__esta_activa=True, periodo_academico__esta_activo=True)
        ],
        "password_help": reglas,
    })


@errores_api
@solo_metodo("POST")
def inscripcion(request):
    if request.user.is_authenticated:
        return respuesta_error("ALREADY_AUTHENTICATED", "Cierre su sesión antes de inscribir otra cuenta.", 409)
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    # forms convierte valores a texto: el contrato JSON exige cadenas reales.
    if set(cuerpo) - set(InscripcionForm.base_fields) or any(not isinstance(valor, str) for valor in cuerpo.values()):
        return respuesta_error("INVALID_REQUEST", "La inscripción contiene campos no permitidos o formatos inválidos.", 400)
    # Comparte el limitador existente, con una clave por IP independiente del login.
    # Cuenta también inscripciones exitosas y no permite eludirlo cambiando de correo.
    permitido, espera = registrar_fallo_acceso(
        "inscripcion_publica", ip_cliente(request), maximos_intentos=settings.MAXIMAS_INSCRIPCIONES_POR_IP,
    )
    if not permitido:
        return respuesta_error("RATE_LIMITED", "Demasiadas inscripciones. Intente nuevamente más tarde.", 429, encabezados={"Retry-After": str(espera)})
    try:
        inscribir_participante(cuerpo, ip=ip_cliente(request))
    except ConfirmacionPendiente:
        return respuesta_error('EMAIL_CONFIRMATION_PENDING', 'Ya intentaste inscribirte y aún no confirmaste tu correo. Puedes reenviar el correo de confirmación.', 409)
    except ReenvioConfirmacionBloqueado as error:
        return respuesta_error('EMAIL_COOLDOWN', 'Tu inscripción está pendiente de confirmación. Revisa tu correo institucional. Podrás reenviarlo cuando se cumplan 5 minutos desde el último envío.',
            429, encabezados={'Retry-After': str(error.segundos)})
    except ValidationError as error:
        return respuesta_error("REGISTRATION_INVALID", "Revise los campos indicados para completar su inscripción.", 422, error.message_dict)
    except CorreoInscripcionNoDisponible:
        return respuesta_error('EMAIL_UNAVAILABLE', 'No se pudo enviar el correo de confirmación. Intente inscribirse más tarde.', 503)
    return respuesta_sin_cache({"registration_status": "pending_email_confirmation"}, estado=201)


@errores_api
@solo_metodo('POST')
def reenviar(request):
    if request.user.is_authenticated:
        return respuesta_error('ALREADY_AUTHENTICATED', 'Cierre su sesión antes de continuar.', 409)
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    if set(cuerpo) != {'email'} or not isinstance(cuerpo['email'], str) or len(cuerpo['email']) > 254:
        return respuesta_error('INVALID_REQUEST', 'Ingrese un correo institucional válido.', 400)
    permitido, espera = registrar_fallo_acceso('reenvio_confirmacion', ip_cliente(request), maximos_intentos=settings.MAXIMAS_INSCRIPCIONES_POR_IP)
    if not permitido:
        return respuesta_error('RATE_LIMITED', 'Demasiadas solicitudes. Intente más tarde.', 429, encabezados={'Retry-After': str(espera)})
    try:
        reenviar_confirmacion(cuerpo['email'])
    except ValidationError as error:
        return respuesta_error('ALREADY_REGISTERED', error.messages[0], 409)
    except ReenvioConfirmacionBloqueado as error:
        return respuesta_error('EMAIL_COOLDOWN', 'Debe esperar 5 minutos desde el último correo antes de reenviar.', 429, encabezados={'Retry-After': str(error.segundos)})
    except CorreoInscripcionNoDisponible:
        return respuesta_error('EMAIL_UNAVAILABLE', 'No se pudo enviar el correo. Intente nuevamente más tarde.', 503)
    return respuesta_sin_cache({'registration_status': 'pending_email_confirmation'})


@errores_api
@solo_metodo('POST')
def confirmar(request):
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    if set(cuerpo) != {'token'} or not isinstance(cuerpo['token'], str) or len(cuerpo['token']) > 1024:
        return respuesta_error('INVALID_REQUEST', 'El enlace no es válido.', 400)
    try:
        confirmar_inscripcion(cuerpo['token'])
    except ValidationError as error:
        return respuesta_error('ACTIVATION_INVALID', error.messages[0], 400)
    return respuesta_sin_cache({'activated': True})
