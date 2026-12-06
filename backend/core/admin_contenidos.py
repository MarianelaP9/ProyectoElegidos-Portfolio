from django import forms
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponseNotAllowed
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from .imagenes_contenidos import responder_imagen, sanear_imagen
from .modelos_contenidos import EnlaceProyecto, Evento, ImagenProyecto, Noticia, Proyecto, Publicacion, Stand
from .models import RegistroCambioEvento
from .servicios_resultados import CAMPOS_PUBLICACION, autorizado_resultados, calcular_conteos, guardar_evento_auditado


def puede_publicar(request):
    return request.user.has_perm("core.publicar_proyecto")


def puede_editar_ficha(request, proyecto):
    if proyecto is None:
        return puede_publicar(request) and request.user.has_perm("core.add_proyecto")
    return request.user.has_perm("core.change_proyecto") and (
        puede_publicar(request)
        or (proyecto.editor_id == request.user.pk and proyecto.estado_publicacion == Publicacion.BORRADOR)
    )


class SelectorImagen(forms.ClearableFileInput):
    template_name = "admin/contenidos/selector_imagen.html"

    def is_initial(self, value):
        return bool(value)


class CargaImagen(forms.FileField):
    widget = SelectorImagen(attrs={"accept": "image/jpeg,image/png,image/webp"})

    def clean(self, data, initial=None):
        archivo = super().clean(data, initial)
        if data:
            archivo = sanear_imagen(archivo)
            archivo.es_imagen_saneada = True
        return archivo


class FormularioImagen(forms.ModelForm):
    imagen = CargaImagen(label="Imagen")


class FormularioNoticia(forms.ModelForm):
    imagen = CargaImagen(label="Imagen", required=False)


class ContenidoProyectoInline(admin.StackedInline):
    extra = 0

    def has_view_permission(self, request, obj=None):
        return puede_editar_ficha(request, obj) or (
            obj is not None
            and (puede_publicar(request) or obj.editor_id == request.user.pk)
            and request.user.has_perm("core.view_proyecto")
        )

    def has_change_permission(self, request, obj=None):
        return puede_editar_ficha(request, obj)

    def has_add_permission(self, request, obj=None):
        return puede_editar_ficha(request, obj)

    def has_delete_permission(self, request, obj=None):
        return puede_editar_ficha(request, obj)


class StandInline(ContenidoProyectoInline):
    model = Stand
    max_num = 1


class ImagenInline(ContenidoProyectoInline):
    model = ImagenProyecto
    form = FormularioImagen

    def get_readonly_fields(self, request, obj=None):
        return () if puede_publicar(request) else ("autorizada",)


class EnlaceInline(ContenidoProyectoInline):
    model = EnlaceProyecto

    def get_readonly_fields(self, request, obj=None):
        return () if puede_publicar(request) else ("autorizado",)


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "periodo_academico", "estado_publicacion", "votacion_abre", "votacion_cierra", "public_vote", "resultados_publicados", "ver_conteos")
    list_filter = ("estado_publicacion", "periodo_academico", "public_vote")
    search_fields = ("titulo",)
    readonly_fields = ("ver_conteos",)
    filter_horizontal = ("administradores_resultados",)
    fieldsets = (
        ("Evento", {"fields": ("periodo_academico", "titulo", "descripcion", "lugar", "estado_publicacion")}),
        ("Ventana de votación", {"fields": ("votacion_abre", "votacion_cierra", "zona_horaria"), "description": "Fechas en UTC; se muestran al público en la zona IANA del evento. Apertura inclusiva y cierre exclusivo."}),
        ("Resultados", {"fields": ("ver_conteos", "administradores_resultados", *CAMPOS_PUBLICACION), "description": "Cada voto vale uno. Los empates se conservan. Activa public_vote para mostrar el conteo a todos durante la votación. Resultados publicados permite la publicación final tras el cierre."}),
    )

    def get_queryset(self, request):
        registros = super().get_queryset(request)
        if request.method == "POST" and getattr(request.resolver_match, "url_name", None) == "core_evento_change":
            registros = registros.select_for_update()
        return registros

    def get_readonly_fields(self, request, obj=None):
        campos = super().get_readonly_fields(request, obj)
        if obj and obj.proyectos.exists():
            campos += ("periodo_academico",)
        if not request.user.is_superuser:
            campos += ("administradores_resultados",)
        if not request.user.is_superuser and (obj is None or not autorizado_resultados(request.user, obj, publicar=True)):
            campos += CAMPOS_PUBLICACION
        return campos

    def save_model(self, request, obj, form, change):
        guardar_evento_auditado(evento=obj, actor=request.user)

    def save_related(self, request, form, formsets, change):
        evento = form.instance
        anteriores = sorted(str(pk) for pk in evento.administradores_resultados.values_list("pk", flat=True))
        super().save_related(request, form, formsets, change)
        actuales = sorted(str(pk) for pk in evento.administradores_resultados.values_list("pk", flat=True))
        if anteriores != actuales:
            RegistroCambioEvento.objects.create(evento=evento, actor=request.user, cambios={"administradores_resultados": {"antes": anteriores, "despues": actuales}})

    def get_urls(self):
        return [path("<uuid:pk>/conteos/", self.admin_site.admin_view(self.conteos), name="core_evento_conteos")] + super().get_urls()

    @admin.display(description="Conteos privados")
    def ver_conteos(self, obj):
        if obj and not obj._state.adding:
            return format_html('<a href="{}">Consultar conteos privados</a>', reverse("admin:core_evento_conteos", args=(obj.pk,)))
        return "Guarda el evento para consultar sus conteos."

    def conteos(self, request, pk):
        if request.method != "GET":
            return HttpResponseNotAllowed(["GET"])
        with transaction.atomic():
            evento = get_object_or_404(Evento.objects.select_for_update(), pk=pk)
            if not autorizado_resultados(request.user, evento):
                raise PermissionDenied
            filas = calcular_conteos(evento)
        respuesta = TemplateResponse(request, "admin/contenidos/conteos.html", {
            **self.admin_site.each_context(request), "title": f"Conteos privados: {evento.titulo}",
            "opts": self.model._meta, "evento": evento, "filas": filas,
            "total": sum(fila["vote_count"] for fila in filas),
        })
        respuesta["Cache-Control"] = "no-store"
        return respuesta


@admin.register(RegistroCambioEvento)
class RegistroCambioEventoAdmin(admin.ModelAdmin):
    list_display = ("evento", "actor", "creado_en")
    readonly_fields = ("evento", "actor", "creado_en", "cambios")

    def get_queryset(self, request):
        registros = super().get_queryset(request)
        return registros if request.user.is_superuser else registros.filter(evento__administradores_resultados=request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Proyecto)
class ProyectoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "evento", "estado_publicacion", "es_elegible", "ver_borrador")
    list_filter = ("estado_publicacion", "es_elegible")
    search_fields = ("titulo", "resumen")
    readonly_fields = ("ver_borrador",)
    inlines = (StandInline, ImagenInline, EnlaceInline)

    def get_queryset(self, request):
        registros = super().get_queryset(request)
        if not puede_publicar(request):
            registros = registros.filter(editor=request.user)
        if request.method == "POST" and getattr(request.resolver_match, "url_name", None) == "core_proyecto_change":
            # Django Admin guarda el formulario y sus inlines en una transacción.
            registros = registros.select_for_update()
        return registros

    def get_readonly_fields(self, request, obj=None):
        campos = super().get_readonly_fields(request, obj)
        if not puede_publicar(request):
            return campos + ("evento", "editor", "carrera", "ramo", "estado_publicacion", "es_elegible")
        return campos + ("evento",) if obj else campos

    def has_add_permission(self, request):
        return puede_publicar(request) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        if obj is None:
            return super().has_change_permission(request)
        return puede_editar_ficha(request, obj)

    def has_view_permission(self, request, obj=None):
        return super().has_view_permission(request, obj) and (
            obj is None or puede_publicar(request) or obj.editor_id == request.user.pk
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def save_formset(self, request, form, formset, change):
        if puede_publicar(request):
            return super().save_formset(request, form, formset, change)
        # Un cambio del editor requiere volver a aprobar el material antes de publicarlo.
        for instancia in formset.save(commit=False):
            if isinstance(instancia, ImagenProyecto):
                instancia.autorizada = False
            if isinstance(instancia, EnlaceProyecto):
                instancia.autorizado = False
            instancia.save()
        for instancia in formset.deleted_objects:
            instancia.delete()
        formset.save_m2m()

    @admin.display(description="Previsualización")
    def ver_borrador(self, obj):
        if obj and not obj._state.adding:
            url = reverse("admin:core_proyecto_previsualizar", args=(obj.pk,))
            return format_html('<a href="{}">Previsualizar ficha guardada</a>', url)
        return "Guarda la ficha para previsualizarla."

    def get_urls(self):
        return [
            path("<uuid:pk>/previsualizar/", self.admin_site.admin_view(self.previsualizar),
                 name="core_proyecto_previsualizar"),
            path("<uuid:pk>/previsualizar/imagen/<uuid:imagen_id>/", self.admin_site.admin_view(self.imagen_privada),
                 name="core_proyecto_imagen_privada"),
        ] + super().get_urls()

    def ficha_visible(self, request, pk):
        proyecto = self.get_object(request, str(pk))
        if proyecto is None:
            raise Http404
        if not self.has_view_permission(request, proyecto):
            raise PermissionDenied
        return proyecto

    def previsualizar(self, request, pk):
        proyecto = self.ficha_visible(request, pk)
        return TemplateResponse(request, "admin/contenidos/previsualizar.html", {
            **self.admin_site.each_context(request),
            "title": f"Previsualización de {proyecto.titulo}",
            "proyecto": proyecto,
        })

    def imagen_privada(self, request, pk, imagen_id):
        proyecto = self.ficha_visible(request, pk)
        imagen = get_object_or_404(proyecto.imagenes, pk=imagen_id)
        return responder_imagen(imagen.imagen)


@admin.register(Noticia)
class NoticiaAdmin(admin.ModelAdmin):
    form = FormularioNoticia
    list_display = ("titulo", "evento", "estado_publicacion", "publicada_en")
    list_filter = ("estado_publicacion", "evento")
    search_fields = ("titulo",)
