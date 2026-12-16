"""Ayudas comunes para los formularios."""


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
