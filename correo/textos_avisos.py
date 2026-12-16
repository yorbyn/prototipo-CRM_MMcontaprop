"""Plantillas de los avisos automáticos a la corredora: sus variables y su texto original.

Se pueden editar en «Correos > Plantillas». Mientras nadie las edite (o si se borran), se usa
el texto de aquí, así el aviso siempre sale.

Estas variables SÍ traen datos privados (teléfono, dirección) porque el aviso lo recibe la
corredora. Por eso van separadas de las que se usan en los correos a clientes."""

# Variables que tienen las dos plantillas.
VARIABLES_COMUNES = {
    "nombre": "Nombre de la persona",
    "correo": "Correo de la persona",
    "telefono": "Teléfono de la persona",
    "mensaje": "Mensaje o comentarios que escribió",
    "enlace_crm": "Enlace para verlo en el CRM",
    "empresa": "Nombre de la corredora",
}

AVISOS = {
    "aviso-captacion": {
        "nombre": "Aviso: propiedad ofrecida en el portal",
        "variables": {
            **VARIABLES_COMUNES,
            "tipo": "Tipo de inmueble",
            "operacion": "Venta o arriendo",
            "direccion": "Dirección del inmueble",
            "comuna": "Comuna del inmueble",
            "region": "Región del inmueble",
            "precio": "Precio esperado",
            "dormitorios": "Cantidad de dormitorios",
            "banos": "Cantidad de baños",
        },
        "asunto": "Nueva captación: {tipo} en {comuna}",
        "cuerpo": """Llegó una propiedad ofrecida desde el portal.

PROPIETARIO
Nombre: {nombre}
Correo: {correo}
Teléfono: {telefono}

PROPIEDAD
Tipo: {tipo}
Operación: {operacion}
Dirección: {direccion}
Comuna: {comuna}
Región: {region}
Precio esperado: {precio}
Dormitorios: {dormitorios}
Baños: {banos}

Comentarios:
{mensaje}

Revisar la solicitud en el CRM: {enlace_crm}
""",
    },
    "aviso-oportunidad": {
        "nombre": "Aviso: consulta recibida en el portal",
        "variables": {
            **VARIABLES_COMUNES,
            "origen": "Desde dónde escribió (ficha o página de contacto)",
            "propiedad": "Título de la propiedad consultada",
            "codigo": "Código de la propiedad",
            "precio": "Precio de la propiedad",
            "comuna": "Comuna de la propiedad",
        },
        "asunto": "Nueva consulta de {nombre}",
        "cuerpo": """Llegó una consulta desde el portal ({origen}).

INTERESADO
Nombre: {nombre}
Correo: {correo}
Teléfono: {telefono}

PROPIEDAD
Propiedad: {propiedad}
Código: {codigo}
Precio: {precio}
Comuna: {comuna}

Mensaje:
{mensaje}

Ver la oportunidad en el CRM: {enlace_crm}
""",
    },
}
