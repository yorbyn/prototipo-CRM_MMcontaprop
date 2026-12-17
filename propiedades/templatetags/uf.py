from django import template

from core.templatetags.formato import formato_miles, precio
from propiedades.uf import uf_a_pesos, valor_uf_hoy

register = template.Library()


@register.filter
def en_pesos(monto, moneda):
    """Para un monto en UF devuelve su equivalente: «≈ $ 114.000.000». En pesos devuelve vacío.
    Uso: {{ p.precio|en_pesos:p.moneda }}"""
    if moneda != "UF":
        return ""
    pesos = uf_a_pesos(monto)
    return f"≈ {precio(pesos)}" if pesos is not None else ""


@register.simple_tag
def uf_hoy():
    """Valor de la UF de hoy ya formateado: «$ 41.412,34», o vacío si no hay. Uso: {% uf_hoy %}"""
    valor = valor_uf_hoy()
    return f"$ {formato_miles(valor, 2)}" if valor is not None else ""
