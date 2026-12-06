from uuid import UUID
from types import SimpleNamespace

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Carrera, Cuenta, Evento, PerfilAcademico, PeriodoAcademico, Ramo, Voto
from .views import exigir_json, respuesta_error, respuesta_sin_cache, solo_metodo
from .servicios_perfiles import seleccion_academica_valida
from .vistas_votacion import api_votacion


def _auth(request):
    if not request.user.is_authenticated:
        return respuesta_error("AUTH_REQUIRED", "Se requiere una sesión válida.", 401)
    return None


def _uuid(value):
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return None


def _perfil_data(perfil, *, pendiente=False):
    return {
        "academic_term_id": str(perfil.periodo_academico_id),
        "career_id": str(perfil.carrera_id) if perfil.carrera_id else None,
        "course_id": str(perfil.ramo_id) if perfil.ramo_id else None,
        "profile_status": PerfilAcademico.Estado.PENDIENTE if pendiente else perfil.estado,
        "confirmed_at": None if pendiente else (perfil.confirmado_en.isoformat().replace("+00:00", "Z") if perfil.confirmado_en else None),
        "editable": True if pendiente else perfil.editable,
    }


def _status(cuenta, periodo):
    if cuenta.rol != Cuenta.Rol.ESTUDIANTE:
        return {"academic_term_id": str(periodo.pk), "requires_academic_profile": False, "profile_status": "not_required", "editable": False}
    perfil = PerfilAcademico.objects.filter(cuenta=cuenta, periodo_academico=periodo).first()
    return {"academic_term_id": str(periodo.pk), "requires_academic_profile": True, "profile_status": perfil.estado if perfil else "pending", "editable": perfil.editable if perfil else True}


def _pagina(request, queryset, serializar, parametros_adicionales=frozenset()):
    permitidos = {"page", "page_size"} | set(parametros_adicionales)
    if set(request.GET) - permitidos or request.body:
        return respuesta_error("INVALID_REQUEST", "La consulta contiene parámetros no permitidos.", 400)
    try:
        page = int(request.GET.get("page", "1"))
        page_size = int(request.GET.get("page_size", "20"))
    except ValueError:
        return respuesta_error("INVALID_REQUEST", "La paginación no es válida.", 400)
    if page < 1 or not 1 <= page_size <= 100:
        return respuesta_error("INVALID_REQUEST", "La paginación no es válida.", 400)
    total = queryset.count()
    inicio = (page - 1) * page_size
    if inicio >= total and page > 1:
        return respuesta_error("PAGE_NOT_FOUND", "La página solicitada no existe.", 404)
    registros = queryset[inicio:inicio + page_size]
    return respuesta_sin_cache({"count": total, "next": None, "previous": None, "results": [serializar(item) for item in registros]})


@solo_metodo("GET")
def carreras(request):
    error = _auth(request)
    if error:
        return error
    return _pagina(request, Carrera.objects.filter(esta_activa=True).order_by("codigo", "id"), lambda carrera: {"career_id": str(carrera.pk), "code": carrera.codigo, "name": carrera.nombre, "is_active": carrera.esta_activa})


@solo_metodo("GET")
def ramos(request):
    error = _auth(request)
    if error:
        return error
    if set(request.GET) - {"career_id", "academic_term_id", "page", "page_size"} or "career_id" not in request.GET or "academic_term_id" not in request.GET:
        return respuesta_error("INVALID_REQUEST", "career_id y academic_term_id son obligatorios.", 400)
    carrera_id = _uuid(request.GET["career_id"])
    periodo_id = _uuid(request.GET["academic_term_id"])
    carrera = Carrera.objects.filter(pk=carrera_id, esta_activa=True).first()
    periodo = PeriodoAcademico.objects.filter(pk=periodo_id).first()
    if not carrera or not periodo:
        return respuesta_error("NOT_FOUND", "El catálogo solicitado no existe.", 404)
    queryset = Ramo.objects.filter(carrera=carrera, periodo_academico=periodo, esta_activo=True).order_by("codigo", "id")
    return _pagina(
        request,
        queryset,
        lambda ramo: {"course_id": str(ramo.pk), "career_id": str(ramo.carrera_id), "academic_term_id": str(ramo.periodo_academico_id), "code": ramo.codigo, "name": ramo.nombre, "is_active": ramo.esta_activo},
        parametros_adicionales={"career_id", "academic_term_id"},
    )


@solo_metodo("GET")
def perfil(request, academic_term_id):
    error = _auth(request)
    if error:
        return error
    periodo = get_object_or_404(PeriodoAcademico, pk=academic_term_id)
    if request.user.rol != Cuenta.Rol.ESTUDIANTE:
        return respuesta_error("PROFILE_NOT_APPLICABLE", "La selección académica no aplica a esta cuenta.", 403)
    registro = PerfilAcademico.objects.filter(cuenta=request.user, periodo_academico=periodo).first()
    if registro is None:
        return respuesta_sin_cache(_perfil_data(SimpleNamespace(periodo_academico_id=periodo.pk, carrera_id=None, ramo_id=None, estado=PerfilAcademico.Estado.PENDIENTE, confirmado_en=None, editable=True), pendiente=True))
    return respuesta_sin_cache(_perfil_data(registro))


@solo_metodo("PUT")
def seleccionar_perfil(request, academic_term_id):
    error = _auth(request)
    if error:
        return error
    if request.user.rol != Cuenta.Rol.ESTUDIANTE:
        return respuesta_error("PROFILE_NOT_APPLICABLE", "La selección académica no aplica a esta cuenta.", 403)
    periodo = get_object_or_404(PeriodoAcademico, pk=academic_term_id)
    cuerpo = exigir_json(request)
    if isinstance(cuerpo, JsonResponse):
        return cuerpo
    if set(cuerpo) != {"career_id", "course_id"}:
        return respuesta_error("INVALID_REQUEST", "La selección debe indicar career_id y course_id.", 400)
    carrera_id = _uuid(cuerpo["career_id"])
    ramo_id = _uuid(cuerpo["course_id"])
    try:
        carrera, ramo = seleccion_academica_valida(periodo=periodo, carrera_id=carrera_id, ramo_id=ramo_id)
    except ValidationError as error:
        return respuesta_error("ACADEMIC_SELECTION_INVALID", "El ramo no corresponde a la carrera o al semestre.", 422, error.message_dict)
    with transaction.atomic():
        registro, creado = PerfilAcademico.objects.select_for_update().get_or_create(cuenta=request.user, periodo_academico=periodo, defaults={"carrera": carrera, "ramo": ramo, "estado": PerfilAcademico.Estado.CONFIRMADO, "confirmado_en": timezone.now()})
        if not creado:
            if registro.estado == PerfilAcademico.Estado.CONFIRMADO:
                if registro.carrera_id == carrera.pk and registro.ramo_id == ramo.pk:
                    return respuesta_sin_cache(_perfil_data(registro))
                return respuesta_error("PROFILE_LOCKED", "La selección académica ya está confirmada.", 409)
            registro.carrera = carrera
            registro.ramo = ramo
            registro.estado = PerfilAcademico.Estado.CONFIRMADO
            registro.confirmado_en = timezone.now()
            registro.save(update_fields=["carrera", "ramo", "estado", "confirmado_en"])
    return respuesta_sin_cache(_perfil_data(registro))


def perfil_endpoint(request, academic_term_id):
    if request.method == "GET":
        return perfil(request, academic_term_id)
    if request.method == "PUT":
        return seleccionar_perfil(request, academic_term_id)
    return respuesta_error("METHOD_NOT_ALLOWED", "El método solicitado no está permitido.", 405, encabezados={"Allow": "GET, PUT"})


@solo_metodo("GET")
def estado_perfil(request, academic_term_id):
    error = _auth(request)
    if error:
        return error
    periodo = get_object_or_404(PeriodoAcademico, pk=academic_term_id)
    return respuesta_sin_cache(_status(request.user, periodo))


@api_votacion("GET")
def elegibilidad(request, event_id):
    evento = get_object_or_404(Evento, pk=event_id, estado_publicacion="published")
    habilitada = request.user.validado
    # La declaración académica se conserva como información, no como permiso.
    requiere_perfil = False
    estado_perfil = "not_required"
    ya_voto = Voto.objects.filter(cuenta=request.user, evento=evento).exists()
    razones = []
    if ya_voto:
        razones.append("ALREADY_VOTED")
    if not habilitada:
        razones.append("NOT_ENABLED")
    if evento.estado_votacion(timezone.now()) != "open":
        razones.append("EVENT_CLOSED")
    return respuesta_sin_cache({"event_id": str(evento.pk), "is_enabled": habilitada, "requires_academic_profile": requiere_perfil, "profile_status": estado_perfil, "participation_status": "voted" if ya_voto else "not_voted", "can_vote": not razones, "reason_codes": razones})
