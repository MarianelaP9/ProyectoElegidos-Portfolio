from .servicios_auditoria import (
    es_auditor_activo,
    excel_estudiantes,
    excel_invitados,
    excel_votos,
    panel as armar_panel,
)
from .views import errores_api, respuesta_error, respuesta_sin_cache, solo_metodo


def _exigir_auditor(vista):
    @solo_metodo("GET")
    @errores_api
    def responder(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_active:
            return respuesta_error("AUTH_REQUIRED", "Se requiere una sesión válida.", 401)
        if not es_auditor_activo(request.user):
            return respuesta_error("AUDIT_FORBIDDEN", "Esta área es solo para el equipo de auditoría.", 403)
        if request.GET or request.body:
            return respuesta_error("INVALID_REQUEST", "La consulta no admite parámetros.", 400)
        return vista(request, *args, **kwargs)

    return responder


@_exigir_auditor
def panel(request):
    return respuesta_sin_cache(armar_panel())


@_exigir_auditor
def estudiantes(request):
    return excel_estudiantes()


@_exigir_auditor
def invitados(request):
    return excel_invitados()


@_exigir_auditor
def votos_consultoria(request):
    try:
        return excel_votos("consultoria", "auditoria-consultoria.xlsx", "Auditoría de Consultoría")
    except LookupError:
        return respuesta_error("NOT_FOUND", "No hay una convocatoria publicada de consultoría.", 404)


@_exigir_auditor
def votos_especialidad(request):
    try:
        return excel_votos("especialidad", "auditoria-especialidad-03.xlsx", "Auditoría de Especialidad 03")
    except LookupError:
        return respuesta_error("NOT_FOUND", "No hay una convocatoria publicada de especialidad 03.", 404)


@_exigir_auditor
def votos_iot(request):
    try:
        return excel_votos("iot", "auditoria-feria-iot.xlsx", "Auditoría de la Feria IoT")
    except LookupError:
        return respuesta_error("NOT_FOUND", "No hay una Feria IoT publicada.", 404)
