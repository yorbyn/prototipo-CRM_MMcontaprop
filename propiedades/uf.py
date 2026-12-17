"""Valor diario de la UF desde la API pública de mindicador.cl (datos del Banco Central).

Cómo funciona, en tres pasos:
1. Si ya tenemos guardado el valor de hoy, se usa ese (no se llama a la API).
2. Si no, se consulta la API y el valor se guarda en la tabla ValorUF con la fecha de hoy.
3. Si la API falla (sin internet, caída), se usa el último valor guardado; si no hay ninguno,
   se devuelve None y las pantallas simplemente no muestran la conversión.
"""
import json
from decimal import Decimal
from urllib.request import urlopen

from django.utils import timezone

from .models import ValorUF

URL_API_UF = "https://mindicador.cl/api/uf"


def consultar_api():
    """Pide la UF a mindicador.cl. La respuesta trae una "serie" con el valor más reciente primero."""
    with urlopen(URL_API_UF, timeout=5) as respuesta:
        datos = json.load(respuesta)
    return Decimal(str(datos["serie"][0]["valor"]))


def valor_uf_hoy():
    """Valor de la UF en pesos para hoy, o None si no se pudo obtener nunca."""
    hoy = timezone.localdate()
    guardado = ValorUF.objects.filter(fecha=hoy).first()
    if guardado:
        return guardado.valor
    try:
        valor = consultar_api()
    except (OSError, ValueError, KeyError, IndexError):
        ultimo = ValorUF.objects.first()  # el más reciente, por el orden del modelo
        return ultimo.valor if ultimo else None
    ValorUF.objects.create(fecha=hoy, valor=valor)
    return valor


def uf_a_pesos(monto_uf):
    """Convierte un monto en UF a pesos con la UF de hoy. None si no hay valor de UF."""
    uf = valor_uf_hoy()
    if uf is None or monto_uf in (None, ""):
        return None
    return Decimal(monto_uf) * uf
