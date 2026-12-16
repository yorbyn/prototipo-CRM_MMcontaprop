import json
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from core.templatetags.formato import precio
from propiedades.forms import PropiedadForm
from propiedades.models import ValorUF
from propiedades.templatetags.uf import en_pesos
from propiedades.uf import valor_uf_hoy


def respuesta_api(valor):
    """Imita la respuesta de mindicador.cl/api/uf."""
    return BytesIO(json.dumps({"serie": [{"fecha": "2026-12-15T03:00:00.000Z", "valor": valor}]}).encode())


class ValorUFTests(TestCase):
    def test_usa_el_valor_guardado_sin_llamar_a_la_api(self):
        ValorUF.objects.create(fecha=timezone.localdate(), valor=Decimal("41000.00"))
        with patch("propiedades.uf.urlopen") as api:
            self.assertEqual(valor_uf_hoy(), Decimal("41000.00"))
            api.assert_not_called()

    def test_consulta_la_api_y_guarda_el_valor_de_hoy(self):
        with patch("propiedades.uf.urlopen", return_value=respuesta_api(41412.34)):
            self.assertEqual(valor_uf_hoy(), Decimal("41412.34"))
        self.assertTrue(ValorUF.objects.filter(fecha=timezone.localdate(), valor=Decimal("41412.34")).exists())

    def test_si_la_api_falla_usa_el_ultimo_valor_guardado(self):
        ValorUF.objects.create(fecha=timezone.localdate() - timedelta(days=3), valor=Decimal("40900.00"))
        with patch("propiedades.uf.urlopen", side_effect=OSError("sin internet")):
            self.assertEqual(valor_uf_hoy(), Decimal("40900.00"))

    def test_sin_api_ni_valores_guardados_no_muestra_conversion(self):
        with patch("propiedades.uf.urlopen", side_effect=OSError("sin internet")):
            self.assertIsNone(valor_uf_hoy())
            self.assertEqual(en_pesos(Decimal("2800"), "UF"), "")

    def test_convierte_uf_a_pesos(self):
        ValorUF.objects.create(fecha=timezone.localdate(), valor=Decimal("40000.00"))
        self.assertEqual(en_pesos(Decimal("2800"), "UF"), "≈ $ 112.000.000")
        self.assertEqual(en_pesos(Decimal("500000"), "CLP"), "")


class FormatoPrecioTests(TestCase):
    def test_formatos(self):
        self.assertEqual(precio(120000000), "$ 120.000.000")
        self.assertEqual(precio(Decimal("4500.5"), "UF"), "UF 4.500,50")
        self.assertEqual(precio(Decimal("2800"), "UF"), "UF 2.800")
        self.assertEqual(precio(None), "Precio a consultar")


class RegionComunaTests(TestCase):
    """La comuna se elige de la lista oficial y la región sale sola de la comuna."""

    def setUp(self):
        from contactos.models import Contacto
        from propiedades.models import TipoPropiedad
        self.tipo = TipoPropiedad.objects.create(nombre="Casa")
        self.dueno = Contacto.objects.create(nombre="Ana", telefono="1", es_propietario=True)
        # UF de hoy ya guardada: así las páginas no llaman a la API real durante las pruebas.
        ValorUF.objects.create(fecha=timezone.localdate(), valor=Decimal("40000"))

    def nueva(self, comuna):
        from propiedades.models import Propiedad
        return Propiedad(titulo="Casa", tipo=self.tipo, operacion="venta", precio=1, propietario=self.dueno,
                         comuna=comuna, direccion_exacta="Calle 1")

    def test_la_migracion_carga_las_16_regiones_y_346_comunas(self):
        from propiedades.models import Comuna, Region
        self.assertEqual(Region.objects.count(), 16)
        self.assertEqual(Comuna.objects.count(), 346)
        self.assertEqual(Region.objects.first().nombre, "Arica y Parinacota")  # de norte a sur

    def test_encuentra_la_comuna_sin_importar_tildes_ni_mayusculas(self):
        from propiedades.models import buscar_comuna
        self.assertEqual(buscar_comuna("  ñuñoa").nombre, "Ñuñoa")
        self.assertEqual(buscar_comuna("NUNOA").region.nombre, "Metropolitana de Santiago")
        self.assertIsNone(buscar_comuna("Narnia"))

    def test_al_guardar_queda_el_nombre_oficial_y_la_region(self):
        p = self.nueva("temuco")
        p.full_clean()
        p.save()
        p.refresh_from_db()
        self.assertEqual((p.comuna, p.region.nombre), ("Temuco", "La Araucanía"))

    def test_una_comuna_que_no_existe_no_se_acepta(self):
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError) as error:
            self.nueva("Narnia").full_clean()
        self.assertIn("comuna", error.exception.message_dict)

    def test_filtro_por_region_en_la_lista(self):
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        for comuna in ("Temuco", "Arica"):
            self.nueva(comuna).save()
        self.client.force_login(get_user_model().objects.create_superuser("admin", "a@a.cl", "x"))
        r = self.client.get(reverse("propiedades:propiedad_lista"), {"region": "09"})
        self.assertEqual([p.comuna for p in r.context["pagina"]], ["Temuco"])

    def test_el_cruce_compara_por_region(self):
        from comercial.cruce import propiedades_para
        from contactos.models import Contacto, PreferenciaBusqueda
        p = self.nueva("Temuco")
        p.estado = "disponible"
        p.save()
        busca_sur = Contacto.objects.create(nombre="Sur", telefono="2", es_interesado=True)
        busca_stgo = Contacto.objects.create(nombre="Stgo", telefono="3", es_interesado=True)
        PreferenciaBusqueda.objects.create(contacto=busca_sur, operacion="venta", region_id="09")
        PreferenciaBusqueda.objects.create(contacto=busca_stgo, operacion="venta", region_id="13")
        self.assertEqual([x["propiedad"] for x in propiedades_para(busca_sur)], [p])
        self.assertEqual(propiedades_para(busca_stgo), [])


class FormularioRegionComunaTests(TestCase):
    """El formulario pide primero la región y después la comuna, y revisa que calcen."""

    def datos(self, region, comuna):
        from captacion.models import SolicitudCaptacion  # noqa: F401  (asegura apps cargadas)
        from propiedades.models import TipoPropiedad
        tipo = TipoPropiedad.objects.create(nombre="Casa")
        return {"nombre": "Ana", "telefono": "912345678", "tipo": tipo.pk, "operacion": "venta",
                "region": region, "comuna": comuna, "direccion": "Calle 1", "moneda": "CLP"}

    def test_region_y_comuna_que_calzan(self):
        from portal.forms import OfrecerPropiedadForm
        form = OfrecerPropiedadForm(data=self.datos("09", "Temuco"))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().region_id, "09")

    def test_comuna_de_otra_region_da_error(self):
        from portal.forms import OfrecerPropiedadForm
        form = OfrecerPropiedadForm(data=self.datos("13", "Temuco"))
        self.assertFalse(form.is_valid())
        self.assertIn("no está en la región", form.errors["comuna"][0])


class TextosVaciosTests(TestCase):
    def test_las_listas_no_muestran_guiones(self):
        html = str(PropiedadForm())
        self.assertNotIn("---------", html)
        self.assertIn("Sin arrendatario", html)
