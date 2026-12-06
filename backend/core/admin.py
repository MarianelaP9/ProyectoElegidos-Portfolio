from io import BytesIO

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django import forms
from django.http import HttpResponse

from . import admin_contenidos  # Registra la administración de contenidos.
from .models import (
    Carrera,
    Cuenta,
    AuditoriaCuenta,
    PeriodoAcademico,
    PerfilAcademico,
    Ramo,
    RevisionDuplicado,
    RegistroRecuperacionCuenta,
    VentanaIntentosAcceso,
    RegistroCorreccionPerfil,
    Voto,
)
from .servicios_autenticacion import (
    deshabilitar_cuenta,
    generar_credencial_temporal,
    habilitar_cuenta,
    huella_acceso,
    operador_autorizado,
    recuperar_acceso_manual,
    validar_cuenta,
)
from .servicios_perfiles import corregir_perfil_academico
from .importacion_invitados import importar_invitados, plantilla_invitados_bytes


class RecuperacionCuentaForm(forms.Form):
    motivo = forms.CharField(widget=forms.Textarea, max_length=500)
    identidad_verificada = forms.BooleanField(required=True, label="Identidad verificada")


class CuentaAdminForm(forms.ModelForm):
    class Meta:
        model = Cuenta
        exclude = ("password", "last_login", "groups", "user_permissions")


class CorreccionPerfilForm(forms.Form):
    carrera = forms.ModelChoiceField(queryset=Carrera.objects.all())
    ramo = forms.ModelChoiceField(queryset=Ramo.objects.all())
    motivo = forms.CharField(widget=forms.Textarea, max_length=500)


class ImportacionInvitadosForm(forms.Form):
    archivo = forms.FileField(label="Planilla Excel (.xlsx)")

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if not archivo.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Selecciona un archivo Excel .xlsx.")
        return archivo


class PerfilAcademicoInline(admin.TabularInline):
    model = PerfilAcademico
    fields = ("periodo_academico", "carrera", "ramo", "estado")
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return operador_autorizado(request.user)

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Cuenta)
class CuentaAdmin(admin.ModelAdmin):
    change_list_template = "admin/core/cuenta/change_list.html"
    form = CuentaAdminForm
    list_display = ("correo", "nombre_visible", "rol", "institucion", "validado", "es_auditor", "is_active", "fecha_registro", "requiere_cambio_clave", "credencial_temporal_expira_en")
    list_filter = ("rol", "validado", "es_auditor", "is_active", "requiere_cambio_clave")
    search_fields = ("correo", "nombre_visible", "institucion", "telefono")
    actions = ("validar", "habilitar", "deshabilitar", "generar_credenciales", "abrir_recuperacion")
    inlines = (PerfilAcademicoInline,)
    ordering = ("-fecha_registro",)
    date_hierarchy = "fecha_registro"

    def get_inlines(self, request, obj):
        # Es una vista de consulta: guardar la cuenta no procesa formularios de perfiles.
        return self.inlines if request.method in {"GET", "HEAD"} else ()

    def has_module_permission(self, request):
        return operador_autorizado(request.user)

    def has_view_permission(self, request, obj=None):
        return operador_autorizado(request.user)

    def has_add_permission(self, request):
        return operador_autorizado(request.user)

    def has_change_permission(self, request, obj=None):
        return operador_autorizado(request.user)

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return ("is_staff", "is_superuser", "is_active", "es_auditor", "credencial_temporal_expira_en", "requiere_cambio_clave", "fecha_registro")

    def save_model(self, request, obj, form, change):
        if not change:
            obj.set_unusable_password()
        super().save_model(request, obj, form, change)
        if not change:
            clave, expira = generar_credencial_temporal(cuenta=obj, actor=request.user, motivo="Creación manual desde Django Admin", ip=request.META.get("REMOTE_ADDR"))
            AuditoriaCuenta.objects.create(cuenta=obj, actor=request.user, operacion="cuenta_creada", detalle={"rol": obj.rol}, huella_ip=huella_acceso(str(obj.pk), request.META.get("REMOTE_ADDR")))
            self.message_user(request, f"Cuenta creada. Credencial temporal (entregar por canal controlado y no volverá a mostrarse): {clave} | expira: {expira.isoformat()}", messages.SUCCESS)
        else:
            AuditoriaCuenta.objects.create(cuenta=obj, actor=request.user, operacion="cuenta_actualizada", detalle={"origen": "Django Admin", "validado": obj.validado}, huella_ip=huella_acceso(str(obj.pk), request.META.get("REMOTE_ADDR")))

    @admin.action(description="Validar para votar las cuentas seleccionadas")
    def validar(self, request, queryset):
        for cuenta in queryset:
            validar_cuenta(cuenta=cuenta, actor=request.user, ip=request.META.get("REMOTE_ADDR"))
        self.message_user(request, "Cuentas validadas manualmente para votar en eventos abiertos.", messages.SUCCESS)

    @admin.action(description="Habilitar cuentas seleccionadas")
    def habilitar(self, request, queryset):
        for cuenta in queryset:
            habilitar_cuenta(cuenta=cuenta, actor=request.user, ip=request.META.get("REMOTE_ADDR"))
        self.message_user(request, "Cuentas habilitadas.", messages.SUCCESS)

    @admin.action(description="Deshabilitar cuentas seleccionadas")
    def deshabilitar(self, request, queryset):
        for cuenta in queryset:
            deshabilitar_cuenta(cuenta=cuenta, actor=request.user, ip=request.META.get("REMOTE_ADDR"))
        self.message_user(request, "Cuentas deshabilitadas y sesiones invalidadas.", messages.SUCCESS)

    @admin.action(description="Generar credencial temporal")
    def generar_credenciales(self, request, queryset):
        credenciales = []
        for cuenta in queryset:
            clave, expira = generar_credencial_temporal(cuenta=cuenta, actor=request.user, motivo="Rotación manual desde Django Admin", ip=request.META.get("REMOTE_ADDR"))
            credenciales.append(f"{cuenta.correo}: {clave} (expira {expira.isoformat()})")
        self.message_user(request, "Entregar por canal controlado; no se almacenan en texto plano: " + " | ".join(credenciales), messages.SUCCESS)

    @admin.action(description="Abrir recuperación de acceso (seleccionar una)")
    def abrir_recuperacion(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "Seleccione exactamente una cuenta.", messages.ERROR)
            return
        cuenta = queryset.first()
        return HttpResponseRedirect(reverse("admin:core_cuenta_recuperar", args=[cuenta.pk]))

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path("importar-invitados/", self.admin_site.admin_view(self.importar_invitados_view), name="core_cuenta_importar_invitados"),
            path("plantilla-invitados.xlsx", self.admin_site.admin_view(self.plantilla_invitados), name="core_cuenta_plantilla_invitados"),
            path("<path:object_id>/recuperar-acceso/", self.admin_site.admin_view(self.recuperar_acceso), name="core_cuenta_recuperar"),
        ]
        return custom + urls

    def importar_invitados_view(self, request):
        if not operador_autorizado(request.user):
            raise PermissionDenied
        form = ImportacionInvitadosForm(request.POST or None, request.FILES or None)
        if request.method == "POST" and form.is_valid():
            try:
                cuentas = importar_invitados(form.cleaned_data["archivo"], actor=request.user, ip=request.META.get("REMOTE_ADDR"))
            except ValidationError as error:
                form.add_error("archivo", error)
            else:
                self.message_user(request, f"Se agregaron {len(cuentas['creados'])} invitados y se omitieron {cuentas['omitidos']} existentes. Las cuentas nuevas quedaron pendientes de validación y sin contraseña.", messages.SUCCESS)
                return HttpResponseRedirect(reverse("admin:core_cuenta_changelist"))
        context = {**self.admin_site.each_context(request), "opts": self.model._meta, "form": form, "title": "Importar invitados desde Excel"}
        return TemplateResponse(request, "admin/core/importar_invitados.html", context)

    def plantilla_invitados(self, request):
        if not operador_autorizado(request.user):
            raise PermissionDenied
        respuesta = HttpResponse(plantilla_invitados_bytes(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        respuesta["Content-Disposition"] = 'attachment; filename="plantilla-invitados.xlsx"'
        return respuesta

    def recuperar_acceso(self, request, object_id):
        if not operador_autorizado(request.user):
            raise PermissionDenied
        cuenta = self.get_object(request, object_id)
        if cuenta is None:
            return HttpResponseRedirect(reverse("admin:core_cuenta_changelist"))
        if request.method == "POST":
            form = RecuperacionCuentaForm(request.POST)
            if form.is_valid():
                registro = recuperar_acceso_manual(cuenta=cuenta, actor=request.user, nueva_clave=None, ip=request.META.get("REMOTE_ADDR"), **form.cleaned_data)
                self.message_user(request, f"Acceso recuperado. Credencial temporal: {registro.credencial_temporal} (expira {registro.credencial_temporal_expira_en.isoformat()}). Entregar por canal controlado.", messages.SUCCESS)
                return HttpResponseRedirect(reverse("admin:core_cuenta_change", args=[cuenta.pk]))
        else:
            form = RecuperacionCuentaForm()
        context = {**self.admin_site.each_context(request), "opts": self.model._meta, "original": cuenta, "form": form, "title": "Recuperar acceso"}
        return TemplateResponse(request, "admin/core/recuperar_cuenta.html", context)


@admin.register(PerfilAcademico)
class PerfilAcademicoAdmin(admin.ModelAdmin):
    list_display = ("cuenta", "periodo_academico", "carrera", "ramo", "estado")
    list_filter = ("estado", "periodo_academico")
    search_fields = ("cuenta__correo", "cuenta__nombre_visible")
    actions = ("abrir_correccion",)

    def get_urls(self):
        return [path("<path:object_id>/corregir/", self.admin_site.admin_view(self.corregir), name="core_perfilacademico_corregir")] + super().get_urls()

    @admin.action(description="Abrir corrección administrativa (seleccionar una)")
    def abrir_correccion(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "Seleccione exactamente un perfil.", messages.ERROR)
            return
        return HttpResponseRedirect(reverse("admin:core_perfilacademico_corregir", args=[queryset.first().pk]))

    def corregir(self, request, object_id):
        if not (request.user.is_authenticated and request.user.is_staff and (request.user.is_superuser or request.user.has_perm("core.change_perfilacademico"))):
            raise PermissionDenied
        perfil = self.get_object(request, object_id)
        if perfil is None:
            return HttpResponseRedirect(reverse("admin:core_perfilacademico_changelist"))
        if request.method == "POST":
            form = CorreccionPerfilForm(request.POST)
            if form.is_valid():
                try:
                    corregir_perfil_academico(perfil=perfil, actor=request.user, **form.cleaned_data)
                except ValidationError as error:
                    form.add_error(None, error)
                else:
                    self.message_user(request, "Corrección registrada y auditada.", messages.SUCCESS)
                    return HttpResponseRedirect(reverse("admin:core_perfilacademico_change", args=[perfil.pk]))
        else:
            form = CorreccionPerfilForm(initial={"carrera": perfil.carrera_id, "ramo": perfil.ramo_id})
        context = {**self.admin_site.each_context(request), "opts": self.model._meta, "original": perfil, "form": form, "title": "Corregir perfil académico"}
        return TemplateResponse(request, "admin/core/corregir_perfil.html", context)


@admin.register(RevisionDuplicado)
class RevisionDuplicadoAdmin(admin.ModelAdmin):
    list_display = ("cuenta_a", "cuenta_b", "estado", "motivo", "creado_en", "resuelto_en")
    list_filter = ("estado",)
    search_fields = ("cuenta_a__correo", "cuenta_b__correo", "motivo")

    def has_module_permission(self, request):
        return operador_autorizado(request.user)

    def has_view_permission(self, request, obj=None):
        return operador_autorizado(request.user)

    def has_add_permission(self, request):
        return operador_autorizado(request.user)

    def has_change_permission(self, request, obj=None):
        return operador_autorizado(request.user)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        detalle = {"revision_id": str(obj.pk), "estado": obj.estado, "motivo": obj.motivo}
        for cuenta in (obj.cuenta_a, obj.cuenta_b):
            AuditoriaCuenta.objects.create(cuenta=cuenta, actor=request.user, operacion="revision_duplicado", detalle=detalle, huella_ip=huella_acceso(str(cuenta.pk), request.META.get("REMOTE_ADDR")))


@admin.register(Voto)
class VotoAdmin(admin.ModelAdmin):
    # No exponer elecciones individuales en la administración habitual.
    def has_module_permission(self, request):
        return False

    def has_view_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(PeriodoAcademico)
admin.site.register(Carrera)
admin.site.register(Ramo)
# Las habilitaciones antiguas se conservan como historial; se gestiona Cuenta.validado.
admin.site.register(RegistroRecuperacionCuenta)
admin.site.register(AuditoriaCuenta)
admin.site.register(RegistroCorreccionPerfil)
admin.site.register(VentanaIntentosAcceso)
