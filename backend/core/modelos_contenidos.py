import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from .imagenes_contenidos import almacen_contenido, sanear_imagen


class Publicacion(models.TextChoices):
    BORRADOR = "draft", "Borrador"
    PUBLICADO = "published", "Publicado"
    OCULTO = "hidden", "Oculto"


def validar_zona_horaria(valor):
    try:
        ZoneInfo(valor)
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise ValidationError("Indica una zona horaria IANA, por ejemplo America/Santiago.") from error


class Evento(models.Model):
    class ControlVotacion(models.TextChoices):
        AUTOMATICO = "auto", "Calendario automático"
        ABIERTO = "open", "Abierto manualmente"
        CERRADO = "closed", "Cerrado manualmente"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    periodo_academico = models.ForeignKey("core.PeriodoAcademico", on_delete=models.PROTECT)
    titulo = models.CharField(max_length=160)
    descripcion = models.TextField()
    lugar = models.CharField(max_length=200, blank=True)
    estado_publicacion = models.CharField(max_length=10, choices=Publicacion.choices, default=Publicacion.BORRADOR)
    votacion_abre = models.DateTimeField()
    votacion_cierra = models.DateTimeField()
    zona_horaria = models.CharField(max_length=64, default="America/Santiago", validators=[validar_zona_horaria])
    control_votacion = models.CharField(
        max_length=6, choices=ControlVotacion.choices,
        default=ControlVotacion.AUTOMATICO,
        help_text="Permite abrir o cerrar manualmente la votación sin alterar el calendario del evento.",
    )
    public_vote = models.BooleanField(
        "Conteo público en tiempo real (public_vote)", default=False,
        help_text="Permite a cualquier visitante consultar el conteo de los proyectos publicados, incluso durante la votación y sin iniciar sesión.",
    )
    resultados_publicados = models.BooleanField(default=False)
    administradores_resultados = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="eventos_resultados_autorizados",
        limit_choices_to={"is_staff": True, "is_active": True},
        help_text="Además de estar asignada, la cuenta necesita el permiso de resultados correspondiente.",
    )

    class Meta:
        ordering = ("-votacion_abre", "id")
        permissions = [
            ("ver_resultados_evento", "Puede ver conteos privados de eventos asignados"),
            ("publicar_resultados_evento", "Puede configurar y publicar resultados de eventos asignados"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(votacion_cierra__gt=F("votacion_abre")), name="evento_ventana_valida"),
        ]

    def __str__(self):
        return self.titulo

    def estado_votacion(self, ahora):
        if self.estado_publicacion != Publicacion.PUBLICADO:
            return "closed"
        if self.control_votacion == self.ControlVotacion.ABIERTO:
            return "open"
        if self.control_votacion == self.ControlVotacion.CERRADO:
            return "closed"
        if ahora < self.votacion_abre:
            return "scheduled"
        if ahora >= self.votacion_cierra:
            return "closed"
        return "open"

    def clean(self):
        super().clean()
        if self.votacion_abre and self.votacion_cierra and self.votacion_abre >= self.votacion_cierra:
            raise ValidationError({"votacion_cierra": "El cierre debe ser posterior a la apertura."})
        if self.resultados_publicados:
            if self.estado_votacion(timezone.now()) != "closed":
                raise ValidationError({"resultados_publicados": "Solo se publican resultados de un evento publicado y con votación cerrada."})
            if not self._state.adding and self.votos.exclude(proyecto__estado_publicacion=Publicacion.PUBLICADO).exists():
                raise ValidationError({"resultados_publicados": "Hay proyectos con votos sin publicar. Revisa su tratamiento antes de publicar resultados."})
            if not self._state.adding and self.votos.exclude(proyecto__evento_id=F("evento_id")).exists():
                raise ValidationError({"resultados_publicados": "Hay votos inconsistentes con el evento del proyecto."})


class Proyecto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="proyectos")
    editor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="fichas_editables",
    )
    carrera = models.ForeignKey("core.Carrera", on_delete=models.PROTECT, null=True, blank=True)
    ramo = models.ForeignKey("core.Ramo", on_delete=models.PROTECT, null=True, blank=True)
    titulo = models.CharField(max_length=160)
    resumen = models.CharField(max_length=400)
    descripcion = models.TextField()
    integrantes_publicos = models.TextField(blank=True, help_text="Nombres autorizados, uno por línea.")
    estado_publicacion = models.CharField(max_length=10, choices=Publicacion.choices, default=Publicacion.BORRADOR)
    es_elegible = models.BooleanField(default=False)

    class Meta:
        ordering = ("titulo", "id")
        permissions = [("publicar_proyecto", "Puede publicar proyectos y gestionar su elegibilidad")]

    def __str__(self):
        return self.titulo

    def clean(self):
        if self.ramo_id and self.evento_id and self.ramo.periodo_academico_id != self.evento.periodo_academico_id:
            raise ValidationError({"ramo": "El ramo debe pertenecer al período académico del evento."})
        if self.ramo_id and self.carrera_id and self.ramo.carrera_id != self.carrera_id:
            raise ValidationError({"ramo": "El ramo debe pertenecer a la carrera seleccionada."})


class Stand(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    proyecto = models.OneToOneField(Proyecto, on_delete=models.CASCADE, related_name="stand")
    nombre = models.CharField(max_length=120)
    ubicacion = models.CharField(max_length=200)
    presentacion_inicio = models.DateTimeField(null=True, blank=True)
    presentacion_fin = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("nombre", "id")
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(presentacion_inicio__isnull=True, presentacion_fin__isnull=True)
                    | Q(presentacion_inicio__isnull=False, presentacion_fin__gt=F("presentacion_inicio"),
                        presentacion_fin__isnull=False)
                ),
                name="stand_horario_valido",
            ),
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        if (self.presentacion_inicio is None) != (self.presentacion_fin is None):
            raise ValidationError("Completa ambos horarios de presentación o deja los dos vacíos.")
        if self.presentacion_inicio and self.presentacion_inicio >= self.presentacion_fin:
            raise ValidationError({"presentacion_fin": "El fin debe ser posterior al inicio."})


class EnlaceProyecto(models.Model):
    class Tipo(models.TextChoices):
        REAL = "real", "Real"
        DEMO = "demo", "Demo"

    proyecto = models.ForeignKey(Proyecto, on_delete=models.CASCADE, related_name="enlaces")
    etiqueta = models.CharField(max_length=120)
    url = models.URLField(max_length=1000, validators=[URLValidator(schemes=["http", "https"])])
    tipo = models.CharField(max_length=4, choices=Tipo.choices)
    autorizado = models.BooleanField(default=False)

    class Meta:
        ordering = ("id",)

    def __str__(self):
        return self.etiqueta


class ContenidoConImagen(models.Model):
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.imagen and not self.imagen._committed:
            archivo = self.imagen.file
            if not getattr(archivo, "es_imagen_saneada", False):
                self.imagen = sanear_imagen(archivo)
        super().save(*args, **kwargs)


class ImagenProyecto(ContenidoConImagen):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    proyecto = models.ForeignKey(Proyecto, on_delete=models.CASCADE, related_name="imagenes")
    imagen = models.ImageField(upload_to="contenidos/", storage=almacen_contenido)
    texto_alternativo = models.CharField(max_length=250)
    posicion = models.PositiveIntegerField(default=0)
    autorizada = models.BooleanField(default=False)

    class Meta:
        ordering = ("posicion", "id")
        verbose_name = "imagen de proyecto"
        verbose_name_plural = "imágenes de proyecto"

    def __str__(self):
        return self.texto_alternativo


class Noticia(ContenidoConImagen):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="noticias")
    titulo = models.CharField(max_length=160)
    cuerpo = models.TextField()
    estado_publicacion = models.CharField(max_length=10, choices=Publicacion.choices, default=Publicacion.BORRADOR)
    publicada_en = models.DateTimeField(default=timezone.now)
    imagen = models.ImageField(upload_to="contenidos/", storage=almacen_contenido, blank=True)
    imagen_autorizada = models.BooleanField(default=False)

    class Meta:
        ordering = ("-publicada_en", "id")

    def __str__(self):
        return self.titulo
