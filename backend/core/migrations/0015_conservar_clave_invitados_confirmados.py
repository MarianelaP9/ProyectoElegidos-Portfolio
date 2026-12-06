from django.db import migrations


def conservar_claves_confirmadas(apps, schema_editor):
    Cuenta = apps.get_model("core", "Cuenta")
    Auditoria = apps.get_model("core", "AuditoriaCuenta")
    Envio = apps.get_model("core", "EnvioInvitacion")
    db = schema_editor.connection.alias
    cuentas = Cuenta.objects.using(db).filter(
        rol="client", is_staff=False, is_superuser=False, es_auditor=False,
        requiere_cambio_clave=True, credencial_temporal_expira_en__isnull=False,
    )
    for cuenta in cuentas.iterator():
        confirmacion = Auditoria.objects.using(db).filter(
            cuenta_id=cuenta.pk, operacion="acceso_invitado_confirmado",
            creado_en__lt=cuenta.credencial_temporal_expira_en,
        ).order_by("-creado_en").first()
        if confirmacion is None:
            continue
        envio = Envio.objects.using(db).filter(
            cuenta_id=cuenta.pk, estado="sent",
        ).order_by("-creado_en").first()
        if envio is None or envio.creado_en > confirmacion.creado_en:
            continue
        # Una recuperación posterior conserva su propio plazo y cambio de clave.
        if Auditoria.objects.using(db).filter(
            cuenta_id=cuenta.pk, creado_en__gte=confirmacion.creado_en,
            operacion__in=["credencial_temporal_generada", "acceso_recuperado"],
        ).exists():
            continue
        Cuenta.objects.using(db).filter(pk=cuenta.pk).update(
            requiere_cambio_clave=False, credencial_temporal_expira_en=None,
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0014_evento_control_votacion")]

    operations = [
        migrations.RunPython(conservar_claves_confirmadas, migrations.RunPython.noop),
    ]
