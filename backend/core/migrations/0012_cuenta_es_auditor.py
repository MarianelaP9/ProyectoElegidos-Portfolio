from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0011_datos_invitado"),
    ]

    operations = [
        migrations.AddField(
            model_name="cuenta",
            name="es_auditor",
            field=models.BooleanField(
                default=False,
                help_text="Permite entrar al área de auditoría para descargar inscripciones y votos nominales. No otorga el administrador de Django ni permiso para votar.",
                verbose_name="Auditor de la muestra",
            ),
        ),
    ]
