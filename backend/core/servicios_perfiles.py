from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import Carrera, Ramo, RegistroCorreccionPerfil


def seleccion_academica_valida(*, periodo, carrera_id, ramo_id):
    """Resuelve una selección del catálogo para inscripción y declaración académica."""
    try:
        carrera = Carrera.objects.filter(pk=carrera_id, esta_activa=True).first()
        ramo = Ramo.objects.filter(
            pk=ramo_id, esta_activo=True, carrera_id=carrera_id,
            periodo_academico=periodo,
        ).first()
    except (ValidationError, ValueError, TypeError):
        carrera = ramo = None
    if not carrera or not ramo:
        raise ValidationError({"course_id": ["Seleccione un ramo válido de la carrera y el período elegidos."]})
    return carrera, ramo


def corregir_perfil_academico(*, perfil, actor, carrera, ramo, motivo):
    if not actor or not actor.is_authenticated:
        raise PermissionDenied("Se requiere una cuenta autenticada")
    if not actor.is_staff or not (
        actor.is_superuser or actor.has_perm("core.change_perfilacademico")
    ):
        raise PermissionDenied("La cuenta no está autorizada para corregir perfiles")
    if not motivo or not motivo.strip():
        raise ValidationError("La corrección requiere un motivo")

    if perfil.cuenta.rol != perfil.cuenta.Rol.ESTUDIANTE:
        raise ValidationError("Solo las cuentas de estudiante tienen perfil académico")
    if not carrera or not ramo or not carrera.esta_activa or not ramo.esta_activo:
        raise ValidationError("La carrera y el ramo deben estar activos")
    if ramo.carrera_id != carrera.pk or ramo.periodo_academico_id != perfil.periodo_academico_id:
        raise ValidationError("El ramo no corresponde a la carrera o al semestre")

    with transaction.atomic():
        carrera_anterior = perfil.carrera
        ramo_anterior = perfil.ramo
        perfil.carrera = carrera
        perfil.ramo = ramo
        perfil.save(
            update_fields=["carrera", "ramo"],
            permitir_correccion=True,
        )
        RegistroCorreccionPerfil.objects.create(
            perfil=perfil,
            actor=actor,
            carrera_anterior=carrera_anterior,
            carrera_nueva=carrera,
            ramo_anterior=ramo_anterior,
            ramo_nuevo=ramo,
            motivo=motivo.strip(),
        )
    return perfil
