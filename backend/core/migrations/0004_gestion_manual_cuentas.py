import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0003_contenidos")]

    operations = [
        migrations.AddField(
            model_name="cuenta",
            name="credencial_temporal_expira_en",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="cuenta",
            name="requiere_cambio_clave",
            field=models.BooleanField(default=False),
        ),
        migrations.CreateModel(
            name="AuditoriaCuenta",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("operacion", models.CharField(max_length=60)),
                ("detalle", models.JSONField(default=dict)),
                ("huella_ip", models.CharField(blank=True, max_length=128)),
                ("creado_en", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="auditorias_realizadas", to=settings.AUTH_USER_MODEL)),
                ("cuenta", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="auditorias", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-creado_en"], "verbose_name": "auditoría de cuenta", "verbose_name_plural": "auditorías de cuentas"},
        ),
    ]
