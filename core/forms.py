"""Ayudas comunes para los formularios."""

from django.contrib import messages


def textos_vacios(form, **textos):
    """Cambia la opción vacía de las listas («---------», la que pone Django) por un texto que se entienda.

    Ej.: textos_vacios(self, tipo="Elige un tipo", arrendatario="Sin arrendatario")
    """
    for nombre, texto in textos.items():
        campo = form.fields.get(nombre)
        if campo is None:  # el formulario pudo haber quitado ese campo
            continue
        if hasattr(campo, "empty_label"):  # lista que sale de la base de datos
            if campo.empty_label is not None:
                campo.empty_label = texto
        else:  # lista con opciones fijas
            campo.choices = [("", texto) if valor == "" else (valor, etiqueta) for valor, etiqueta in campo.choices]


def errores_como_mensajes(request, form):
    """Muestra los errores de un formulario como mensajes de la página.
    Se usa en los formularios chicos que se envían desde una ficha y vuelven a ella."""
    for errores in form.errors.values():
        for error in errores:
            messages.error(request, error)
