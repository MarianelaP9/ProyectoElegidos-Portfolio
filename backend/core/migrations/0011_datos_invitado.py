from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0010_conteo_publico_evento")]

    operations = [
        migrations.AddField(model_name="cuenta", name="telefono", field=models.CharField(blank=True, max_length=40)),
        migrations.AddField(model_name="cuenta", name="institucion", field=models.CharField(blank=True, max_length=180)),
    ]
