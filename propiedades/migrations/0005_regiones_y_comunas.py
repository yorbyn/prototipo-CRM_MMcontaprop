"""Crea las tablas Region y Comuna y las llena con la copia incluida (datos_chile.py).
Así el sistema tiene las 16 regiones y 346 comunas aunque no haya internet."""
from django.db import migrations, models
from django.utils.text import slugify


def cargar(apps, schema_editor):
    from propiedades.datos_chile import COMUNAS, REGIONES
    Region = apps.get_model("propiedades", "Region")
    Comuna = apps.get_model("propiedades", "Comuna")
    for orden, (codigo, nombre) in enumerate(REGIONES, start=1):
        region = Region.objects.create(codigo=codigo, nombre=nombre, orden=orden)
        Comuna.objects.bulk_create(Comuna(region=region, nombre=c, clave=slugify(c)) for c in COMUNAS[codigo])


class Migration(migrations.Migration):

    dependencies = [
        ("propiedades", "0004_valor_uf"),
    ]

    operations = [
        migrations.CreateModel(
            name="Region",
            fields=[
                ("codigo", models.CharField(max_length=2, primary_key=True, serialize=False, verbose_name="código")),
                ("nombre", models.CharField(max_length=80, verbose_name="nombre")),
                ("orden", models.PositiveSmallIntegerField(default=0, verbose_name="orden de norte a sur")),
            ],
            options={"verbose_name": "región", "verbose_name_plural": "regiones", "ordering": ["orden", "codigo"]},
        ),
        migrations.CreateModel(
            name="Comuna",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=80, verbose_name="nombre")),
                ("clave", models.SlugField(editable=False, max_length=80, unique=True, verbose_name="clave")),
                ("region", models.ForeignKey(on_delete=models.deletion.PROTECT, related_name="comunas",
                                             to="propiedades.region", verbose_name="región")),
            ],
            options={"verbose_name": "comuna", "verbose_name_plural": "comunas", "ordering": ["nombre"]},
        ),
        migrations.RunPython(cargar, migrations.RunPython.noop),
    ]
