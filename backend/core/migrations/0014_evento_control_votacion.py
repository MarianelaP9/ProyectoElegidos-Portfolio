from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0013_envio_invitacion")]

    operations = [
        migrations.AddField(
            model_name="evento",
            name="control_votacion",
            field=models.CharField(
                choices=[
                    ("auto", "Calendario automático"),
                    ("open", "Abierto manualmente"),
                    ("closed", "Cerrado manualmente"),
                ],
                default="auto",
                help_text="Permite abrir o cerrar manualmente la votación sin alterar el calendario del evento.",
                max_length=6,
            ),
        ),
    ]
