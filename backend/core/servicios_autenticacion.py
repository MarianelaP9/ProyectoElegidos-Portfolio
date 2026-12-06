import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied
from django.contrib.sessions.models import Session
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import (
    AuditoriaCuenta,
    Cuenta,
    EnvioInvitacion,
    RegistroRecuperacionCuenta,
    VentanaIntentosAcceso,
    normalizar_identificador,
)


def operador_autorizado(actor):
    return bool(actor and actor.is_authenticated and actor.is_staff and (actor.is_superuser or actor.has_perm("core.change_cuenta")))


def gestor_invitados_autorizado(actor):
    """El perfil auditor administra invitados desde la web de la muestra."""
    return bool(actor and actor.is_authenticated and actor.is_active and (
        actor.es_auditor or operador_autorizado(actor)
    ))


def _exigir_operador(actor):
    if not operador_autorizado(actor):
        raise PermissionDenied("La cuenta no está autorizada para gestionar cuentas")


def _auditar(*, cuenta, actor, operacion, detalle=None, ip=None):
    return AuditoriaCuenta.objects.create(cuenta=cuenta, actor=actor, operacion=operacion, detalle=detalle or {}, huella_ip=huella_acceso(str(cuenta.pk), ip))


def generar_credencial_temporal(*, cuenta, actor, motivo, ip=None):
    _exigir_operador(actor)
    if not motivo or not motivo.strip():
        raise ValueError("La operación requiere un motivo")
    clave = secrets.token_urlsafe(18)
    expira = timezone.now() + timedelta(seconds=settings.DURACION_CREDENCIAL_TEMPORAL)
    with transaction.atomic():
        cuenta.set_password(clave)
        cuenta.credencial_temporal_expira_en = expira
        cuenta.requiere_cambio_clave = True
        cuenta.save(update_fields=["password", "credencial_temporal_expira_en", "requiere_cambio_clave"])
        invalidar_sesiones_de_cuenta(cuenta)
        _auditar(cuenta=cuenta, actor=actor, operacion="credencial_temporal_generada", ip=ip, detalle={"expira_en": expira.isoformat(), "motivo": motivo.strip()})
    return clave, expira


def habilitar_cuenta(*, cuenta, actor, ip=None):
    _exigir_operador(actor)
    with transaction.atomic():
        cuenta.is_active = True
        cuenta.save(update_fields=["is_active"])
        return _auditar(cuenta=cuenta, actor=actor, operacion="cuenta_habilitada", ip=ip)


def validar_cuenta(*, cuenta, actor, ip=None):
    """Permite a la organización habilitar una cuenta excepcionalmente."""
    _exigir_operador(actor)
    with transaction.atomic():
        cuenta.validado = True
        cuenta.save(update_fields=["validado"])
        return _auditar(cuenta=cuenta, actor=actor, operacion="cuenta_validada", ip=ip)


def confirmar_acceso_invitado(cuenta, *, ip=None):
    """Comprueba la credencial vigente y confirma el primer acceso de un invitado."""
    with transaction.atomic():
        registro = Cuenta.objects.select_for_update().get(pk=cuenta.pk)
        # Un reenvío puede haber cambiado la credencial después de authenticate().
        if not registro.is_active or registro.password != cuenta.password:
            return False
        if registro.requiere_cambio_clave and (
            not registro.credencial_temporal_expira_en or registro.credencial_temporal_expira_en <= timezone.now()
        ):
            return False
        if (registro.rol == Cuenta.Rol.CLIENTE
                and not registro.is_staff and not registro.is_superuser and not registro.es_auditor
                and registro.envios_invitacion.filter(estado=EnvioInvitacion.Estado.ENVIADA).exists()
                and not registro.auditorias.filter(operacion="acceso_invitado_confirmado").exists()):
            registro.validado = True
            registro.requiere_cambio_clave = False
            registro.credencial_temporal_expira_en = None
            registro.save(update_fields=[
                "validado", "requiere_cambio_clave", "credencial_temporal_expira_en",
            ])
            _auditar(cuenta=registro, actor=registro, operacion="acceso_invitado_confirmado",
                     detalle={"validado": True}, ip=ip)
        cuenta.validado = registro.validado
        cuenta.requiere_cambio_clave = registro.requiere_cambio_clave
        cuenta.credencial_temporal_expira_en = registro.credencial_temporal_expira_en
        return True


def deshabilitar_cuenta(*, cuenta, actor, ip=None):
    _exigir_operador(actor)
    with transaction.atomic():
        cuenta.is_active = False
        cuenta.save(update_fields=["is_active"])
        invalidar_sesiones_de_cuenta(cuenta)
        return _auditar(cuenta=cuenta, actor=actor, operacion="cuenta_deshabilitada", ip=ip)


def huella_acceso(login, ip):
    valor = f"{normalizar_identificador(login)}|{ip or 'desconocida'}".encode()
    return hmac.new(
        settings.SECRET_KEY.encode(), valor, hashlib.sha256
    ).hexdigest()


def limpiar_intentos_antiguos():
    limite = timezone.now() - timedelta(seconds=settings.RETENCION_INTENTOS_ACCESO)
    VentanaIntentosAcceso.objects.filter(actualizado_en__lt=limite).delete()


def _obtener_ventana_bloqueada(clave, ahora):
    try:
        VentanaIntentosAcceso.objects.get_or_create(
            clave=clave,
            defaults={"inicio_ventana": ahora},
        )
    except IntegrityError:
        pass
    return VentanaIntentosAcceso.objects.select_for_update().get(clave=clave)


def comprobar_limite_acceso(login, ip):
    limpiar_intentos_antiguos()
    ahora = timezone.now()
    clave = huella_acceso(login, ip)

    with transaction.atomic():
        registro = _obtener_ventana_bloqueada(clave, ahora)
        if ahora - registro.inicio_ventana >= timedelta(
            seconds=settings.VENTANA_INTENTOS_ACCESO
        ):
            registro.inicio_ventana = ahora
            registro.intentos = 0
            registro.bloqueado_hasta = None
            registro.save(update_fields=["inicio_ventana", "intentos", "bloqueado_hasta", "actualizado_en"])

        if registro.bloqueado_hasta and registro.bloqueado_hasta > ahora:
            segundos = max(1, int((registro.bloqueado_hasta - ahora).total_seconds()))
            return False, segundos
        return True, 0


def registrar_fallo_acceso(login, ip, *, maximos_intentos=None):
    ahora = timezone.now()
    clave = huella_acceso(login, ip)

    with transaction.atomic():
        registro = _obtener_ventana_bloqueada(clave, ahora)
        if ahora - registro.inicio_ventana >= timedelta(
            seconds=settings.VENTANA_INTENTOS_ACCESO
        ):
            registro.inicio_ventana = ahora
            registro.intentos = 0
            registro.bloqueado_hasta = None

        if registro.bloqueado_hasta and registro.bloqueado_hasta > ahora:
            segundos = max(1, int((registro.bloqueado_hasta - ahora).total_seconds()))
            return False, segundos

        registro.intentos += 1
        limite = settings.MAXIMOS_INTENTOS_ACCESO if maximos_intentos is None else maximos_intentos
        if registro.intentos >= limite:
            registro.bloqueado_hasta = ahora + timedelta(
                seconds=settings.DURACION_BLOQUEO_ACCESO
            )
        registro.save(
            update_fields=[
                "inicio_ventana",
                "intentos",
                "bloqueado_hasta",
                "actualizado_en",
            ]
        )
        return True, 0


def limpiar_fallos_acceso(login, ip):
    # Un login simultáneo puede estar esperando esta fila: reiniciar sin borrarla.
    ahora = timezone.now()
    VentanaIntentosAcceso.objects.filter(clave=huella_acceso(login, ip)).update(
        intentos=0, bloqueado_hasta=None, inicio_ventana=ahora, actualizado_en=ahora,
    )


def permisos_de_cuenta(cuenta):
    permisos = ["view_own_profile", "view_own_participation"]
    if cuenta.is_superuser or cuenta.has_perm("core.change_cuenta"):
        permisos.append("manage_accounts")
    if cuenta.is_active and cuenta.is_staff and (
        cuenta.is_superuser
        or cuenta.has_perm("core.ver_resultados_evento") and cuenta.eventos_resultados_autorizados.exists()
    ):
        permisos.append("view_event_results")
    return permisos


def invalidar_sesiones_de_cuenta(cuenta):
    identificador = str(cuenta.pk)
    for sesion in Session.objects.all():
        if sesion.get_decoded().get("_auth_user_id") == identificador:
            sesion.delete()


def recuperar_acceso_manual(
    *, cuenta, actor, nueva_clave, motivo, identidad_verificada, ip=None
):
    if not actor or not actor.is_authenticated:
        raise PermissionDenied("Se requiere una cuenta autenticada")
    if not actor.is_staff or not (
        actor.is_superuser or actor.has_perm("core.change_cuenta")
    ):
        raise PermissionDenied("La cuenta no está autorizada para recuperar acceso")
    _exigir_operador(actor)
    if not identidad_verificada:
        raise PermissionDenied("La identidad debe verificarse antes de recuperar acceso")
    if not motivo or not motivo.strip():
        raise ValueError("La recuperación requiere un motivo")

    if nueva_clave is None:
        nueva_clave = secrets.token_urlsafe(18)
    validate_password(nueva_clave, user=cuenta)
    expira = timezone.now() + timedelta(seconds=settings.DURACION_CREDENCIAL_TEMPORAL)
    with transaction.atomic():
        cuenta.set_password(nueva_clave)
        cuenta.credencial_temporal_expira_en = expira
        cuenta.requiere_cambio_clave = True
        cuenta.save(update_fields=["password", "credencial_temporal_expira_en", "requiere_cambio_clave"])
        invalidar_sesiones_de_cuenta(cuenta)
        registro = RegistroRecuperacionCuenta.objects.create(
            cuenta=cuenta,
            actor=actor,
            motivo=motivo.strip(),
            identidad_verificada=True,
            huella_ip=huella_acceso(str(cuenta.pk), ip),
        )
        _auditar(cuenta=cuenta, actor=actor, operacion="acceso_recuperado", ip=ip, detalle={"expira_en": expira.isoformat(), "motivo": motivo.strip()})
    registro.credencial_temporal = nueva_clave
    registro.credencial_temporal_expira_en = expira
    return registro
