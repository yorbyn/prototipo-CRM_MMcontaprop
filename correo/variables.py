"""Panel de variables de los correos: los botones que agregan un dato al asunto o al mensaje."""

# Cómo se agrupan los botones. Cada pantalla muestra solo las variables que puede usar.
GRUPOS = [
    ("Persona", "bi-person", ["nombre", "correo", "telefono", "mensaje", "origen"]),
    ("Propiedad", "bi-house", ["propiedad", "codigo", "tipo", "operacion", "precio", "direccion", "comuna", "region",
                               "dormitorios", "banos", "enlace"]),
    ("Corredora", "bi-building", ["empresa", "telefono_empresa", "enlace_crm"]),
]

# Datos inventados para la vista previa de las plantillas.
EJEMPLOS = {
    "nombre": "Ana Pérez", "correo": "ana@ejemplo.cl", "telefono": "+56 9 1234 5678",
    "mensaje": "Hola, me gustaría recibir más información.", "origen": "ficha de una propiedad",
    "propiedad": "Casa con patio en Temuco", "codigo": "MM-0001", "tipo": "Casa", "operacion": "Venta",
    "precio": "UF 3.000", "direccion": "Calle Ejemplo 123", "comuna": "Temuco", "region": "La Araucanía",
    "dormitorios": "3", "banos": "2", "enlace": "https://ejemplo.cl/propiedades/MM-0001/",
    "empresa": "MMCONTAPROP", "telefono_empresa": "+56 9 8765 4321", "enlace_crm": "https://ejemplo.cl/crm/",
}


def panel_de_plantilla(variables):
    """Al editar una plantilla, cada botón agrega la variable: {nombre}."""
    return _agrupar(variables, lambda v: {"detalle": "{%s}" % v, "insertar": "{%s}" % v})


def panel_de_correo(variables, valores, con_contacto):
    """Al escribir un correo, cada botón agrega el dato real. Las variables sin dato quedan desactivadas."""
    def boton(variable):
        if variable in valores:
            return {"detalle": valores[variable], "insertar": valores[variable]}
        if variable == "nombre" and not con_contacto:  # todavía no se elige el destinatario
            return {"detalle": "Se completa al enviar", "insertar": "{nombre}"}
        return {"detalle": "Sin dato", "insertar": ""}
    return _agrupar(variables, boton)


def _agrupar(variables, boton):
    grupos = []
    for titulo, icono, claves in GRUPOS:
        botones = [{"nombre": variables[clave], **boton(clave)} for clave in claves if clave in variables]
        if botones:
            grupos.append({"titulo": titulo, "icono": icono, "botones": botones})
    return grupos
