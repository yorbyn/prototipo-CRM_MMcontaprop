"""Avisos automáticos a la corredora cuando llega algo desde el portal.

Se llaman cuando la solicitud o la oportunidad ya está guardada. Si el correo falla, no se
pierde nada: el visitante no ve ningún error y el aviso queda en «Correos enviados» con su error."""
from django.conf import settings

from core.templatetags.formato import precio

from .envio import entregar
from .models import Mensaje, PlantillaCorreo, reemplazar

SIN_DATO = "No indicado"


def _avisar(clave, valores, *, responder_a, **relaciones):
    """Arma el aviso con su plantilla y lo envía. responder_a es el correo de la persona: al apretar
    «Responder», la corredora le escribe directo a ella."""
    if not settings.CORREO_AVISOS:  # no hay a quién avisar (ver CORREO_AVISOS en .env)
        return
    plantilla = PlantillaCorreo.de_aviso(clave)
    # Lo que la persona dejó en blanco se muestra como «No indicado».
    valores = {variable: SIN_DATO if valor in (None, "") else valor for variable, valor in valores.items()}
    valores["empresa"] = settings.EMPRESA["nombre"]
    asunto = " ".join(reemplazar(plantilla.asunto, valores).split())  # el asunto va en una sola línea
    mensaje = Mensaje(es_aviso=True, para=settings.CORREO_AVISOS, asunto=asunto[:150],
                      cuerpo=reemplazar(plantilla.cuerpo, valores),
                      plantilla=plantilla if plantilla.pk else None, **relaciones)
    entregar(mensaje, responder_a=responder_a)


def avisar_captacion(solicitud, request):
    """Alguien ofreció su propiedad en «Ofrecer mi propiedad»."""
    _avisar("aviso-captacion", {
        "nombre": solicitud.nombre,
        "correo": solicitud.email,
        "telefono": solicitud.telefono,
        "mensaje": solicitud.comentarios,
        "enlace_crm": request.build_absolute_uri(solicitud.get_absolute_url()),
        "tipo": solicitud.tipo.nombre,
        "operacion": solicitud.get_operacion_display(),
        "direccion": solicitud.direccion,
        "comuna": solicitud.comuna,
        "region": solicitud.region.nombre if solicitud.region else "",
        "precio": precio(solicitud.precio_esperado, solicitud.moneda) if solicitud.precio_esperado else "",
        "dormitorios": solicitud.dormitorios,
        "banos": solicitud.banos,
    }, responder_a=solicitud.email, solicitud=solicitud)


def avisar_oportunidad(oportunidad, datos, request):
    """Alguien escribió desde la ficha de una propiedad o desde la página «Contacto».
    datos es lo que escribió recién: su ficha de contacto puede tener datos más antiguos."""
    propiedad = oportunidad.propiedad
    _avisar("aviso-oportunidad", {
        "nombre": datos["nombre"],
        "correo": datos["email"],
        "telefono": datos["telefono"],
        "mensaje": datos["mensaje"],
        "enlace_crm": request.build_absolute_uri(oportunidad.get_absolute_url()),
        "origen": "ficha de una propiedad" if propiedad else "página de contacto",
        "propiedad": propiedad.titulo if propiedad else "Consulta general, sin propiedad",
        "codigo": propiedad.codigo if propiedad else "-",
        "precio": precio(propiedad.precio, propiedad.moneda) if propiedad else "-",
        "comuna": propiedad.comuna if propiedad else "-",
    }, responder_a=datos["email"], oportunidad=oportunidad, contacto=oportunidad.contacto, propiedad=propiedad)


def reenviar(mensaje):
    """Vuelve a intentar un aviso que falló, al correo de avisos configurado ahora.
    Devuelve True si se envió."""
    mensaje.para = settings.CORREO_AVISOS or mensaje.para
    if mensaje.solicitud:
        responder_a = mensaje.solicitud.email
    else:
        responder_a = mensaje.contacto.email if mensaje.contacto else ""
    return entregar(mensaje, responder_a=responder_a)
