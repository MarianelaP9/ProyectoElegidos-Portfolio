import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0004_gestion_manual_cuentas")]

    operations = [
        migrations.CreateModel(
            name="RegistroCorreccionPerfil",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("motivo", models.CharField(max_length=500)),
                ("creado_en", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="correcciones_perfil_realizadas", to=settings.AUTH_USER_MODEL)),
                ("carrera_anterior", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="correcciones_como_anterior", to="core.carrera")),
                ("carrera_nueva", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="correcciones_como_nueva", to="core.carrera")),
                ("perfil", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="correcciones", to="core.perfilacademico")),
                ("ramo_anterior", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="correcciones_como_anterior", to="core.ramo")),
                ("ramo_nuevo", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="correcciones_como_nueva", to="core.ramo")),
            ],
            options={"ordering": ["-creado_en"], "verbose_name": "corrección de perfil académico", "verbose_name_plural": "correcciones de perfiles académicos"},
        ),
    ]
