from decimal import Decimal, InvalidOperation

from django import template

from core.validators import normalizar_rut

register = template.Library()


def formato_miles(numero, decimales=0):
    """Número con formato chileno: 1234567 -> '1.234.567'; con 2 decimales, 4500.5 -> '4.500,50'."""
    texto = f"{numero:,.{decimales}f}"  # formato inglés: 4,500.50
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


@register.filter
def precio(valor, moneda="CLP"):
    """Formatea un precio: '$ 120.000.000' o 'UF 4.500,5' (sin ',00' si es entero)."""
    if valor in (None, ""):
        return "Precio a consultar"
    try:
        valor = Decimal(valor)
    except (InvalidOperation, TypeError, ValueError):
        return valor
    if moneda == "UF":
        return "UF " + formato_miles(valor, 2).removesuffix(",00")
    return "$ " + formato_miles(valor)


@register.filter
def rut(valor):
    """Formatea un RUT almacenado como '12345678-9' -> '12.345.678-9'."""
    r = normalizar_rut(valor)
    if not r or "-" not in r:
        return valor or ""
    cuerpo, dv = r.split("-")
    return f"{formato_miles(int(cuerpo))}-{dv}"


@register.filter
def lineas(valor):
    """Divide un texto en líneas no vacías."""
    return [l.strip() for l in (valor or "").splitlines() if l.strip()]


@register.simple_tag(takes_context=True)
def url_con(context, **kwargs):
    """Conserva los parámetros GET actuales y reemplaza los indicados (paginación)."""
    params = context["request"].GET.copy()
    for k, v in kwargs.items():
        params[k] = v
    return "?" + params.urlencode()
