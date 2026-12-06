from django import forms
import hashlib
import math
import secrets
from django.utils import timezone
from django.conf import settings
from django.core import signing, mail
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import translation

from .models import AuditoriaCuenta, Cuenta, PerfilAcademico, PeriodoAcademico, normalizar_identificador
from .servicios_autenticacion import huella_acceso
from .servicios_perfiles import seleccion_academica_valida


class InscripcionForm(forms.Form):
    display_name = forms.CharField(max_length=160)
    email = forms.EmailField(max_length=254)
    password = forms.CharField(max_length=1024, strip=False)
    password_confirmation = forms.CharField(max_length=1024, strip=False)
    academic_term_id = forms.ModelChoiceField(
        queryset=PeriodoAcademico.objects.filter(esta_activo=True), required=False,
    )
    career_id = forms.UUIDField(required=False)
    course_id = forms.UUIDField(required=False)

    def clean_email(self):
        correo = normalizar_identificador(self.cleaned_data["email"])
        if correo.rsplit('@', 1)[-1] != settings.STUDENT_EMAIL_DOMAIN:
            raise ValidationError(f'Debe ingresar un correo académico válido @{settings.STUDENT_EMAIL_DOMAIN}.')
        existente = Cuenta.objects.filter(correo=correo).first()
        if existente and confirmacion_pendiente(existente):
            exigir_espera_confirmacion(existente)
            raise ConfirmacionPendiente
        if existente:
            raise ValidationError("Ya existe una cuenta con este correo. Inicie sesión o contacte a la organización.")
        return correo

    def clean(self):
        datos = super().clean()
        clave = datos.get("password")
        if clave:
            cuenta = Cuenta(correo=datos.get("email", ""), nombre_visible=datos.get("display_name", ""))
            try:
                # El usuario personalizado usa correo/nombre_visible en lugar de email/username.
                cuenta.email = cuenta.correo
                cuenta.first_name = cuenta.nombre_visible
                validate_password(clave, user=cuenta)
            except ValidationError as error:
                self.add_error("password", error)
        if clave and datos.get("password_confirmation") and clave != datos["password_confirmation"]:
            self.add_error("password_confirmation", "Las contraseñas no coinciden.")

        campos_academicos = ("academic_term_id", "career_id", "course_id")
        for campo in campos_academicos:
            if not datos.get(campo) and campo not in self.errors:
                self.add_error(campo, "Este campo es obligatorio para estudiantes.")
        if all(datos.get(campo) for campo in campos_academicos):
            try:
                datos["carrera"], datos["ramo"] = seleccion_academica_valida(
                    periodo=datos["academic_term_id"], carrera_id=datos["career_id"], ramo_id=datos["course_id"],
                )
            except ValidationError as error:
                for campo, mensajes in error.message_dict.items():
                    self.add_error(campo, mensajes)
        return datos


def inscribir_participante(datos, *, ip=None):
    # Los campos de autorización nunca se aceptan desde el cliente.
    if set(datos) - set(InscripcionForm.base_fields):
        raise ValidationError({"__all__": ["La inscripción contiene campos no permitidos."]})
    with translation.override("es"):
        form = InscripcionForm(datos)
        if not form.is_valid():
            raise ValidationError(dict(form.errors))
    datos = form.cleaned_data
    cuenta = Cuenta(
        correo=datos["email"], nombre_visible=datos["display_name"],
        rol=Cuenta.Rol.ESTUDIANTE,
        validado=False, is_active=False, is_staff=False, is_superuser=False,
    )
    # Calcular el hash antes de abrir la transacción evita retener el bloqueo de SQLite.
    cuenta.set_password(datos["password"])
    try:
        with transaction.atomic():
            cuenta.save(force_insert=True)
            PerfilAcademico.objects.create(
                cuenta=cuenta, periodo_academico=datos["academic_term_id"],
                carrera=datos["carrera"], ramo=datos["ramo"],
            )
            AuditoriaCuenta.objects.create(
                cuenta=cuenta, actor=cuenta, operacion="cuenta_inscrita",
                detalle={"origen": "inscripcion_publica", "rol": cuenta.rol, "validado": False},
                huella_ip=huella_acceso(str(cuenta.pk), ip),
            )
            enviar_confirmacion(cuenta)
    except IntegrityError:
        # La restricción única también protege dos envíos simultáneos del mismo correo.
        if Cuenta.objects.filter(correo=cuenta.correo).exists():
            raise ValidationError({"email": ["Ya existe una cuenta con este correo. Inicie sesión o contacte a la organización."]}) from None
        raise
    return cuenta


class CorreoInscripcionNoDisponible(Exception):
    pass


class ConfirmacionPendiente(Exception):
    pass


class ReenvioConfirmacionBloqueado(Exception):
    def __init__(self, segundos):
        self.segundos = segundos


def exigir_espera_confirmacion(cuenta):
    ultimo = cuenta.auditorias.filter(operacion='confirmacion_estudiante_enviada').order_by('-creado_en', '-pk').first()
    enviado_en = ultimo.creado_en if ultimo else cuenta.fecha_registro
    restante = math.ceil(settings.ESPERA_REENVIO_CONFIRMACION - (timezone.now() - enviado_en).total_seconds())
    if restante > 0:
        raise ReenvioConfirmacionBloqueado(restante)


def confirmacion_pendiente(cuenta):
    return (cuenta.rol == Cuenta.Rol.ESTUDIANTE and not cuenta.is_active and not cuenta.validado
            and not cuenta.is_staff and not cuenta.is_superuser and not cuenta.es_auditor
            and cuenta.correo.endswith('@' + settings.STUDENT_EMAIL_DOMAIN)
            and cuenta.auditorias.filter(operacion='cuenta_inscrita').exists()
            and not cuenta.auditorias.filter(operacion='correo_estudiante_confirmado').exists())


def reenviar_confirmacion(correo):
    with transaction.atomic():
        cuenta = Cuenta.objects.select_for_update().filter(correo=normalizar_identificador(correo)).first()
        if not cuenta or not confirmacion_pendiente(cuenta):
            raise ValidationError('La cuenta ya está registrada o no tiene una confirmación pendiente.')
        exigir_espera_confirmacion(cuenta)
        enviar_confirmacion(cuenta)


def enviar_confirmacion(cuenta):
    if not settings.CORREO_CONFIGURADO:
        raise CorreoInscripcionNoDisponible
    from .servicios_correo import ASUNTO_INVITACION
    nonce = secrets.token_urlsafe(32)
    token = signing.dumps({'id': str(cuenta.pk), 'nonce': nonce}, salt='confirmar-estudiante')
    contexto = {'nombre': cuenta.nombre_visible, 'usuario': cuenta.correo,
                'activacion': f'{settings.URL_PLATAFORMA}/confirmar-inscripcion#token={token}'}
    mensaje = EmailMultiAlternatives(subject=ASUNTO_INVITACION,
        body=render_to_string('correos/invitacion.txt', contexto), to=[cuenta.correo])
    mensaje.attach_alternative(render_to_string('correos/invitacion.html', contexto), 'text/html')
    try:
        if not mail.mailers.default.send_messages([mensaje]):
            raise CorreoInscripcionNoDisponible
    except Exception as error:
        raise CorreoInscripcionNoDisponible from error
    AuditoriaCuenta.objects.create(cuenta=cuenta, actor=cuenta, operacion='confirmacion_estudiante_enviada',
        detalle={'huella': hashlib.sha256(nonce.encode()).hexdigest()})


def confirmar_inscripcion(token):
    try:
        datos = signing.loads(token, salt='confirmar-estudiante', max_age=settings.VIGENCIA_ENLACE_CONFIRMACION)
        with transaction.atomic():
            cuenta = Cuenta.objects.select_for_update().get(pk=datos['id'], rol=Cuenta.Rol.ESTUDIANTE,
                is_active=False, is_staff=False, is_superuser=False, es_auditor=False)
            ultimo = cuenta.auditorias.filter(operacion='confirmacion_estudiante_enviada').order_by('-creado_en', '-pk').first()
            if not ultimo or not secrets.compare_digest(ultimo.detalle.get('huella', ''), hashlib.sha256(datos['nonce'].encode()).hexdigest()):
                raise ValidationError('El enlace fue reemplazado. Abra el correo de confirmación más reciente.')
            if not cuenta.auditorias.filter(operacion='cuenta_inscrita').exists():
                raise ValidationError('El enlace no es válido.')
            if cuenta.auditorias.filter(operacion='correo_estudiante_confirmado').exists():
                raise ValidationError('El enlace ya fue utilizado.')
            cuenta.is_active = True
            cuenta.validado = True
            cuenta.save(update_fields=['is_active', 'validado'])
            AuditoriaCuenta.objects.create(cuenta=cuenta, actor=cuenta, operacion='correo_estudiante_confirmado')
    except (signing.BadSignature, Cuenta.DoesNotExist, ValueError, TypeError, KeyError):
        raise ValidationError('El enlace es inválido, ya fue utilizado o venció. Vuelva a inscribirse para solicitar un nuevo correo.') from None
