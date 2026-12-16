"""Cambia la zona de las preferencias por la región. «Norte», «centro» o «sur» abarcan varias
regiones, así que las preferencias quedan en «cualquier región»: revísalas en cada interesado."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("contactos", "0002_initial"),
        ("propiedades", "0005_regiones_y_comunas"),
    ]

    operations = [
        migrations.AddField(
            model_name="preferenciabusqueda",
            name="region",
            field=models.ForeignKey(blank=True, null=True, on_delete=models.deletion.PROTECT,
                                    related_name="preferencias", to="propiedades.region", verbose_name="región"),
        ),
        migrations.RemoveField(model_name="preferenciabusqueda", name="zona"),
    ]
