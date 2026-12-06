"""Envío de invitaciones por correo a las personas invitadas.

La invitación genera una credencial nueva y envía
los datos de acceso. La contraseña solo existe en memoria durante el envío: no se
guarda en texto plano ni se registra en auditoría.
"""

import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import OuterRef, Subquery, Q, Case, When, Value, BooleanField
from django.template.loader import render_to_string
from django.utils import timezone

from .models import AuditoriaCuenta, Cuenta, EnvioInvitacion
from .servicios_autenticacion import gestor_invitados_autorizado, huella_acceso, invalidar_sesiones_de_cuenta

logger = logging.getLogger(__name__)

ASUNTO_INVITACION = (
    "Invitación a la exposición de proyectos de Ingeniería Civil Informática "
    "— Muestra académica de proyectos"
)
ESPERA_REENVIO_MASIVO = timedelta(hours=1)


class EnvioNoDisponible(Exception):
    """El servidor no tiene SMTP configurado."""


class EnvioRechazado(Exception):
    """El servidor de correo no aceptó el mensaje."""


class ReenvioBloqueado(Exception):
    """El invitado recibió una invitación demasiado reciente para el envío masivo."""


class InvitadoYaIngresado(Exception):
    """La persona ya accedió o está habilitada y no necesita otra invitación."""


def condicion_ingreso():
    confirmados = AuditoriaCuenta.objects.filter(operacion="acceso_invitado_confirmado").values("cuenta_id")
    return Q(validado=True) | Q(last_login__isnull=False) | Q(pk__in=confirmados)


def correo_habilitado():
    return bool(settings.CORREO_CONFIGURADO)


def invitados():
    """Cuentas de invitado gestionables: nunca personal, auditores ni estudiantes."""
    return Cuenta.objects.filter(rol=Cuenta.Rol.CLIENTE, is_staff=False, is_superuser=False, es_auditor=False)


def con_ultimo_envio(queryset):
    ultimo = EnvioInvitacion.objects.filter(cuenta=OuterRef("pk")).order_by("-creado_en")
    enviado = ultimo.filter(estado=EnvioInvitacion.Estado.ENVIADA)
    return queryset.annotate(
        has_logged_in=Case(When(condicion_ingreso(), then=Value(True)), default=Value(False), output_field=BooleanField()),
        ultimo_exito_en=Subquery(enviado.values("creado_en")[:1]),
        ultimo_estado=Subquery(ultimo.values("estado")[:1]),
        ultimo_envio_en=Subquery(ultimo.values("creado_en")[:1]),
    )


def sin_invitar():
    """Invitados disponibles: sin envío exitoso durante la última hora."""
    return con_ultimo_envio(invitados()).filter(is_active=True).exclude(condicion_ingreso()).filter(
        Q(ultimo_exito_en__isnull=True) | Q(ultimo_exito_en__lte=timezone.now() - ESPERA_REENVIO_MASIVO)
    ).order_by("nombre_visible", "correo")


def _mensaje(cuenta, clave):
    contexto = {
        "nombre": cuenta.nombre_visible,
        "enlace": f"{settings.URL_PLATAFORMA}/acceso",
        "usuario": cuenta.correo,
        "clave": clave,
    }
    mensaje = EmailMultiAlternatives(
        subject=ASUNTO_INVITACION,
        body=render_to_string("correos/invitacion.txt", contexto),
        to=[cuenta.correo],
    )
    mensaje.attach_alternative(render_to_string("correos/invitacion.html", contexto), "text/html")
    return mensaje


def _exigir_envio(actor):
    if not gestor_invitados_autorizado(actor):
        raise PermissionDenied("La cuenta no está autorizada para gestionar invitados")
    if not correo_habilitado():
        raise EnvioNoDisponible("El envío de correos no está configurado")


def enviar_invitacion(*, cuenta, actor, ip=None, mailer=None, reenvio_inmediato=False):
    """Genera la credencial y envía el correo; el primer acceso habilita el voto.

    Si el envío falla se revierte todo: la contraseña anterior sigue vigente y
    solo queda registrado el intento fallido. Devuelve el EnvioInvitacion creado.
    Lanza Cuenta.DoesNotExist si la cuenta no es un invitado activo.
    El envío individual puede omitir la espera reservada al envío masivo.
    """
    _exigir_envio(actor)
    clave = secrets.token_urlsafe(12)
    try:
        with transaction.atomic():
            # Bloquea la cuenta: dos envíos simultáneos no dejan dos contraseñas distintas.
            cuenta = invitados().select_for_update().get(pk=cuenta.pk, is_active=True)
            if invitados().filter(pk=cuenta.pk).filter(condicion_ingreso()).exists():
                raise InvitadoYaIngresado
            if not reenvio_inmediato and cuenta.envios_invitacion.filter(
                estado=EnvioInvitacion.Estado.ENVIADA,
                creado_en__gt=timezone.now() - ESPERA_REENVIO_MASIVO,
            ).exists():
                raise ReenvioBloqueado
            expira = timezone.now() + timedelta(seconds=settings.DURACION_CREDENCIAL_INVITACION)
            cuenta.set_password(clave)
            cuenta.credencial_temporal_expira_en = expira
            cuenta.requiere_cambio_clave = True
            cuenta.save(update_fields=["password", "credencial_temporal_expira_en", "requiere_cambio_clave"])
            invalidar_sesiones_de_cuenta(cuenta)
            envio = EnvioInvitacion.objects.create(cuenta=cuenta, actor=actor, estado=EnvioInvitacion.Estado.ENVIADA)
            AuditoriaCuenta.objects.create(
                cuenta=cuenta, actor=actor, operacion="invitacion_enviada",
                detalle={"validado": cuenta.validado, "credencial_expira_en": expira.isoformat()},
                huella_ip=huella_acceso(str(cuenta.pk), ip),
            )
            # El envío va al final de la transacción: si el servidor lo rechaza, nada se guarda.
            if not (mailer or mail.mailers.default).send_messages([_mensaje(cuenta, clave)]):
                raise EnvioRechazado("El servidor de correo no aceptó el mensaje")
    except (Cuenta.DoesNotExist, ReenvioBloqueado, InvitadoYaIngresado):
        raise
    except Exception as error:
        logger.warning("No se pudo enviar la invitación a la cuenta %s: %s", cuenta.pk, type(error).__name__)
        return EnvioInvitacion.objects.create(
            cuenta=cuenta, actor=actor, estado=EnvioInvitacion.Estado.FALLIDA,
            error=type(error).__name__[:200],
        )
    return envio


def enviar_invitaciones_pendientes(*, actor, ip=None, excluir=()):
    """Envía un lote a los invitados disponibles, con una sola conexión SMTP.

    El lote está acotado para que cada solicitud termine antes del tiempo límite de
    Gunicorn; la interfaz repite la solicitud mientras queden pendientes y haya envíos.
    """
    _exigir_envio(actor)
    lote = list(sin_invitar().exclude(pk__in=excluir)[: settings.LOTE_INVITACIONES])
    enviados = fallidos = 0
    if lote:
        with mail.mailers.default as mailer:
            for cuenta in lote:
                try:
                    envio = enviar_invitacion(cuenta=cuenta, actor=actor, ip=ip, mailer=mailer)
                except (ReenvioBloqueado, Cuenta.DoesNotExist, InvitadoYaIngresado):
                    continue
                if envio.estado == EnvioInvitacion.Estado.ENVIADA:
                    enviados += 1
                else:
                    fallidos += 1
    intentados = list(excluir) + [str(c.pk) for c in lote]
    return {"sent": enviados, "failed": fallidos,
            "remaining": sin_invitar().exclude(pk__in=intentados).count(), "attempted_ids": intentados}
