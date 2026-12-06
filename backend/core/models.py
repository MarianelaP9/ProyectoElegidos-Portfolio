import re
import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from .modelos_contenidos import EnlaceProyecto, Evento, ImagenProyecto, Noticia, Proyecto, Stand


def normalizar_identificador(value):
    return " ".join(str(value or "").strip().split()).casefold()


class GestorCuentas(BaseUserManager):
    use_in_migrations = True

    def create_user(self, correo, password=None, **extra_fields):
        correo = normalizar_identificador(correo)
        if not correo:
            raise ValueError("El correo es obligatorio")
        cuenta = self.model(correo=correo, **extra_fields)
        cuenta.set_password(password)
        cuenta.save(using=self._db)
        return cuenta

    def create_superuser(self, correo, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("La cuenta administradora debe tener is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("La cuenta administradora debe tener is_superuser=True")
        return self.create_user(correo, password, **extra_fields)


class Cuenta(AbstractBaseUser, PermissionsMixin):
    class Rol(models.TextChoices):
        ESTUDIANTE = "student", "Estudiante"
        EMPRENDEDOR = "entrepreneur", "Emprendedor"
        CLIENTE = "client", "Cliente"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    correo = models.EmailField(max_length=254, unique=True)
    nombre_visible = models.CharField(max_length=160)
    telefono = models.CharField(max_length=40, blank=True)
    institucion = models.CharField(max_length=180, blank=True)
    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.ESTUDIANTE)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    validado = models.BooleanField(
        "Validado", default=False,
        help_text="Permite votar una vez en cada evento con votación abierta, sin habilitaciones por evento ni declaración académica obligatoria.",
    )
    es_auditor = models.BooleanField(
        "Auditor de la muestra", default=False,
        help_text="Permite entrar al área de auditoría para descargar inscripciones y votos nominales. No otorga el administrador de Django ni permiso para votar.",
    )
    credencial_temporal_expira_en = models.DateTimeField(null=True, blank=True)
    requiere_cambio_clave = models.BooleanField(default=False)
    fecha_registro = models.DateTimeField(default=timezone.now)

    objects = GestorCuentas()

    USERNAME_FIELD = "correo"
    REQUIRED_FIELDS = ["nombre_visible"]

    def clean(self):
        super().clean()
        self.correo = normalizar_identificador(self.correo)

    def save(self, *args, **kwargs):
        self.correo = normalizar_identificador(self.correo)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre_visible or self.correo


class AuditoriaCuenta(models.Model):
    cuenta = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="auditorias")
    actor = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="auditorias_realizadas")
    operacion = models.CharField(max_length=60)
    detalle = models.JSONField(default=dict)
    huella_ip = models.CharField(max_length=128, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        verbose_name = "auditoría de cuenta"
        verbose_name_plural = "auditorías de cuentas"


class EnvioInvitacion(models.Model):
    """Cada intento de enviar la invitación por correo; el último define el estado del invitado."""

    class Estado(models.TextChoices):
        ENVIADA = "sent", "Enviada"
        FALLIDA = "failed", "Fallida"

    cuenta = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="envios_invitacion")
    actor = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="invitaciones_enviadas")
    estado = models.CharField(max_length=10, choices=Estado.choices)
    # Solo el tipo de error, nunca la credencial ni la respuesta completa del servidor SMTP.
    error = models.CharField(max_length=200, blank=True)
    creado_en = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-creado_en"]
        indexes = [models.Index(fields=["cuenta", "-creado_en"], name="envio_invitacion_cuenta_idx")]
        verbose_name = "envío de invitación"
        verbose_name_plural = "envíos de invitaciones"


class PeriodoAcademico(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    codigo = models.CharField(max_length=40, unique=True)
    nombre = models.CharField(max_length=160)
    esta_activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["codigo"]

    def __str__(self):
        return self.nombre


class Carrera(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    codigo = models.CharField(max_length=40, unique=True)
    nombre = models.CharField(max_length=160)
    esta_activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["codigo"]

    def __str__(self):
        return self.nombre


class Ramo(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    carrera = models.ForeignKey(Carrera, on_delete=models.PROTECT, related_name="ramos")
    periodo_academico = models.ForeignKey(
        PeriodoAcademico, on_delete=models.PROTECT, related_name="ramos"
    )
    codigo = models.CharField(max_length=40)
    nombre = models.CharField(max_length=160)
    esta_activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["codigo"]
        constraints = [
            models.UniqueConstraint(
                fields=["carrera", "periodo_academico", "codigo"],
                name="unique_course_per_career_term_code",
            )
        ]

    def __str__(self):
        return self.nombre


class PerfilAcademico(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pending", "Pendiente"
        CONFIRMADO = "confirmed", "Confirmado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cuenta = models.ForeignKey(
        Cuenta, on_delete=models.PROTECT, related_name="perfiles_academicos"
    )
    periodo_academico = models.ForeignKey(
        PeriodoAcademico, on_delete=models.PROTECT, related_name="perfiles_academicos"
    )
    carrera = models.ForeignKey(
        Carrera,
        on_delete=models.PROTECT,
        related_name="perfiles_academicos",
        null=True,
        blank=True,
    )
    ramo = models.ForeignKey(
        Ramo,
        on_delete=models.PROTECT,
        related_name="perfiles_academicos",
        null=True,
        blank=True,
    )
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.PENDIENTE
    )
    confirmado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cuenta", "periodo_academico"],
                name="unique_profile_per_account_term",
            ),
            models.CheckConstraint(
                condition=(
                    Q(estado="pending", confirmado_en__isnull=True)
                    | Q(estado="confirmed", confirmado_en__isnull=False)
                ),
                name="profile_status_matches_confirmation",
            ),
        ]

    @property
    def editable(self):
        return self.estado == self.Estado.PENDIENTE

    def clean(self):
        super().clean()
        if self.cuenta_id and self.cuenta.rol != Cuenta.Rol.ESTUDIANTE:
            raise ValidationError("Solo las cuentas de estudiante pueden tener perfil académico")
        if self.ramo_id:
            if self.ramo.carrera_id != self.carrera_id:
                raise ValidationError("El ramo debe pertenecer a la carrera seleccionada")
            if self.ramo.periodo_academico_id != self.periodo_academico_id:
                raise ValidationError("El ramo debe pertenecer al período seleccionado")
        if self.estado == self.Estado.CONFIRMADO and not self.carrera_id:
            raise ValidationError("Un perfil confirmado requiere una carrera")
        if self.estado == self.Estado.CONFIRMADO and not self.ramo_id:
            raise ValidationError("Un perfil confirmado requiere un ramo")

    def save(self, *args, **kwargs):
        permitir_correccion = kwargs.pop("permitir_correccion", False)
        if self.pk and not self._state.adding and not permitir_correccion:
            anterior = type(self).objects.get(pk=self.pk)
            campos_protegidos = (
                "cuenta_id",
                "periodo_academico_id",
                "carrera_id",
                "ramo_id",
                "estado",
                "confirmado_en",
            )
            if anterior.estado == self.Estado.CONFIRMADO and any(
                getattr(anterior, campo) != getattr(self, campo)
                for campo in campos_protegidos
            ):
                raise ValidationError(
                    "Un perfil académico confirmado solo puede corregirse mediante una operación autorizada"
                )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.cuenta} / {self.periodo_academico}"


class RegistroCorreccionPerfil(models.Model):
    perfil = models.ForeignKey(PerfilAcademico, on_delete=models.PROTECT, related_name="correcciones")
    actor = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="correcciones_perfil_realizadas")
    carrera_anterior = models.ForeignKey(Carrera, on_delete=models.PROTECT, null=True, blank=True, related_name="correcciones_como_anterior")
    carrera_nueva = models.ForeignKey(Carrera, on_delete=models.PROTECT, null=True, blank=True, related_name="correcciones_como_nueva")
    ramo_anterior = models.ForeignKey(Ramo, on_delete=models.PROTECT, null=True, blank=True, related_name="correcciones_como_anterior")
    ramo_nuevo = models.ForeignKey(Ramo, on_delete=models.PROTECT, null=True, blank=True, related_name="correcciones_como_nueva")
    motivo = models.CharField(max_length=500)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        verbose_name = "corrección de perfil académico"
        verbose_name_plural = "correcciones de perfiles académicos"


class VentanaIntentosAcceso(models.Model):
    clave = models.CharField(max_length=128, unique=True)
    inicio_ventana = models.DateTimeField()
    intentos = models.PositiveIntegerField(default=0)
    bloqueado_hasta = models.DateTimeField(null=True, blank=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "ventana de intentos de acceso"
        verbose_name_plural = "ventanas de intentos de acceso"


class RegistroRecuperacionCuenta(models.Model):
    cuenta = models.ForeignKey(
        Cuenta, on_delete=models.PROTECT, related_name="recuperaciones_de_acceso"
    )
    actor = models.ForeignKey(
        Cuenta, on_delete=models.PROTECT, related_name="recuperaciones_realizadas"
    )
    motivo = models.CharField(max_length=500)
    identidad_verificada = models.BooleanField(default=False)
    huella_ip = models.CharField(max_length=128, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "registro de recuperación de cuenta"
        verbose_name_plural = "registros de recuperación de cuentas"


class HabilitacionVotoEvento(models.Model):
    """Habilitación de voto por evento; el evento pertenece a otro módulo."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cuenta = models.ForeignKey(
        Cuenta, on_delete=models.PROTECT, related_name="habilitaciones_voto"
    )
    evento_id = models.CharField(max_length=128)
    esta_habilitada = models.BooleanField(default=False)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cuenta", "evento_id"],
                name="unique_account_event_eligibility",
            )
        ]

    def clean(self):
        super().clean()
        self.evento_id = str(self.evento_id or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.evento_id):
            raise ValidationError(
                "El identificador del evento debe usar solo letras, números, guion o guion bajo"
            )

    def save(self, *args, **kwargs):
        self.evento_id = str(self.evento_id or "").strip()
        super().save(*args, **kwargs)


class Voto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="votos")
    cuenta = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="votos")
    proyecto = models.ForeignKey(Proyecto, on_delete=models.PROTECT, related_name="votos")
    clave_idempotencia = models.UUIDField(editable=False)
    registrado_en = models.DateTimeField(default=timezone.now, editable=False)
    tipo_votante = models.CharField(max_length=20, choices=Cuenta.Rol.choices, null=True, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["evento", "cuenta"], name="unique_vote_per_event_account"),
            models.CheckConstraint(condition=Q(tipo_votante__isnull=True) | Q(tipo_votante__in=["student", "entrepreneur", "client"]), name="voto_tipo_valido"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Un voto registrado no se puede editar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Un voto registrado no se puede eliminar.")


class RegistroCambioEvento(models.Model):
    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="cambios_administrativos")
    actor = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="cambios_evento_realizados")
    cambios = models.JSONField()
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-creado_en", "-pk")
        verbose_name = "cambio administrativo de evento"
        verbose_name_plural = "cambios administrativos de eventos"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("La auditoría del evento no se puede editar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("La auditoría del evento no se puede eliminar.")


class RevisionDuplicado(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pending", "Pendiente"
        CONFIRMADO = "confirmed", "Duplicado confirmado"
        DESCARTADO = "rejected", "No es duplicado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cuenta_a = models.ForeignKey(
        Cuenta, on_delete=models.PROTECT, related_name="revisiones_duplicado_como_a"
    )
    cuenta_b = models.ForeignKey(
        Cuenta, on_delete=models.PROTECT, related_name="revisiones_duplicado_como_b"
    )
    motivo = models.CharField(max_length=255)
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.PENDIENTE
    )
    notas_revision = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    resuelto_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(cuenta_a=F("cuenta_b")),
                name="duplicate_review_distinct_accounts",
            ),
            models.UniqueConstraint(
                fields=["cuenta_a", "cuenta_b"],
                name="unique_duplicate_review_pair",
            ),
        ]

    def clean(self):
        super().clean()
        if self.cuenta_a_id == self.cuenta_b_id:
            raise ValidationError("Una revisión requiere dos cuentas diferentes")

    def save(self, *args, **kwargs):
        if self.cuenta_a_id and self.cuenta_b_id and self.cuenta_a_id > self.cuenta_b_id:
            self.cuenta_a_id, self.cuenta_b_id = self.cuenta_b_id, self.cuenta_a_id
        super().save(*args, **kwargs)
