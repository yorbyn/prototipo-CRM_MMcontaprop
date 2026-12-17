"""Cambia la zona (norte, centro, sur) por la región de Chile, que sale de la comuna ya guardada.
Si una comuna no está en la lista (mal escrita), queda sin región y al editarla se pide elegirla."""
from django.db import migrations, models
from django.utils.text import slugify


def llenar_region(apps, schema_editor):
    Comuna = apps.get_model("propiedades", "Comuna")
    Modelo = apps.get_model("captacion", "SolicitudCaptacion")
    for obj in Modelo.objects.all():
        comuna = Comuna.objects.filter(clave=slugify(obj.comuna or "")).first()
        if comuna:
            obj.comuna, obj.region_id = comuna.nombre, comuna.region_id
            obj.save(update_fields=["comuna", "region"])


class Migration(migrations.Migration):

    dependencies = [
        ("captacion", "0002_initial"),
        ("propiedades", "0005_regiones_y_comunas"),
    ]

    operations = [
        migrations.AddField(
            model_name="solicitudcaptacion",
            name="region",
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=models.deletion.PROTECT,
                                    related_name="solicitudes", to="propiedades.region", verbose_name="región"),
        ),
        migrations.RunPython(llenar_region, migrations.RunPython.noop),
        migrations.RemoveField(model_name="solicitudcaptacion", name="zona"),
    ]
