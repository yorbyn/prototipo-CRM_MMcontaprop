import json
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from core.templatetags.formato import precio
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
