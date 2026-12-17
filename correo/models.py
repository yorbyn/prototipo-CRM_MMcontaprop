"""
Correo, nivel 1: enviar correos desde el CRM con plantillas y dejarlos en el
historial. Se envía por el SMTP de Gmail con una contraseña de aplicación
(configurada en .env). Las respuestas llegan a la bandeja habitual (Reply-To).
"""
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse

from core.models import Auditado
from core.templatetags.formato import precio

from .textos_avisos import AVISOS

# Variables disponibles en las plantillas para escribir a un contacto y qué significan.
VARIABLES = {
    "nombre": "Nombre del contacto",
    "propiedad": "Título de la propiedad",
    "codigo": "Código de la propiedad",
    "precio": "Precio de la propiedad",
    "comuna": "Comuna de la propiedad",
    "enlace": "Enlace a la ficha pública (solo si está publicada)",
    "empresa": "Nombre de la corredora",
    "telefono_empresa": "Teléfono de la corredora",
}
PATRON = re.compile(r"\{(\w+)\}")


def variables_desconocidas(texto, variables=VARIABLES):
    return sorted({v for v in PATRON.findall(texto or "") if v not in variables})


def reemplazar(texto, valores):
    """Sustituye {variable} por su valor. Si la variable no está en valores, la deja como está."""
    return PATRON.sub(lambda m: str(valores.get(m.group(1), m.group(0))), texto or "")


def variables_sin_dato(texto, valores):
    """Las variables del texto que no se pueden reemplazar: mal escritas o sin un valor."""
    return sorted({v for v in PATRON.findall(texto or "") if v not in valores})


class PlantillaCorreo(Auditado):
    """Texto que se reutiliza en los correos. Las que tienen una clave de AVISOS son las
    automáticas: las usa el sistema y no se ofrecen al escribirle a un contacto."""
    nombre = models.CharField(max_length=80)
    clave = models.SlugField(max_length=40, unique=True,
                             help_text="Identificador interno, sin espacios. Ej.: envio-ficha")
    asunto = models.CharField(max_length=150)
    cuerpo = models.TextField(max_length=5000)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "plantilla de correo"
        verbose_name_plural = "plantillas de correo"

    def __str__(self):
        return self.nombre

    def clean(self):
        desconocidas = variables_desconocidas(f"{self.asunto} {self.cuerpo}", self.variables)
        if desconocidas:
            raise ValidationError("Variables no reconocidas: " + ", ".join("{" + v + "}" for v in desconocidas)
                                  + ". Use solo las de la lista.")

    @property
    def variables(self):
        """Las variables que puede usar esta plantilla: las de su aviso o las de los correos a contactos."""
        return AVISOS[self.clave]["variables"] if self.clave in AVISOS else VARIABLES

    @classmethod
    def para_contactos(cls):
        """Las plantillas para escribirle a un contacto (todas menos las automáticas)."""
        return cls.objects.exclude(clave__in=AVISOS)

    @classmethod
    def de_aviso(cls, clave):
        """La plantilla automática guardada o, si nadie la ha editado, una con el texto original."""
        aviso = AVISOS[clave]
        return cls.objects.filter(clave=clave).first() or cls(
            clave=clave, nombre=aviso["nombre"], asunto=aviso["asunto"], cuerpo=aviso["cuerpo"])


class Mensaje(Auditado):
    """Cada correo enviado (o que falló) desde el CRM: los escritos a un contacto y los avisos
    automáticos a la corredora (es_aviso=True) cuando llega algo desde el portal."""

    class Estado(models.TextChoices):
        ENVIADO = "enviado", "Enviado"
        ERROR = "error", "Error al enviar"

    # El aviso de una captación no tiene contacto: la ficha se crea recién al aceptar la solicitud.
    contacto = models.ForeignKey("contactos.Contacto", on_delete=models.PROTECT, null=True, blank=True,
                                 related_name="mensajes")
    propiedad = models.ForeignKey("propiedades.Propiedad", on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="mensajes")
    oportunidad = models.ForeignKey("comercial.Oportunidad", on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="mensajes")
    solicitud = models.ForeignKey("captacion.SolicitudCaptacion", on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="mensajes")
    es_aviso = models.BooleanField("aviso automático", default=False)
    plantilla = models.ForeignKey(PlantillaCorreo, on_delete=models.SET_NULL, null=True, blank=True)
    para = models.EmailField()
    asunto = models.CharField(max_length=150)
    cuerpo = models.TextField()
    estado = models.CharField(max_length=8, choices=Estado.choices)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-creado", "-id"]
        verbose_name = "correo enviado"
        verbose_name_plural = "correos enviados"

    def __str__(self):
        return f"{self.asunto} → {self.para}"


def valores_para(contacto, propiedad=None, request=None):
    """Valores de las variables que tienen dato (las demás no vienen). contacto puede ser None si aún no
    se elige. De la propiedad solo se usan datos PÚBLICOS."""
    empresa = settings.EMPRESA
    v = {"nombre": contacto.nombre if contacto else "", "empresa": empresa["nombre"],
         "telefono_empresa": empresa["telefono"]}
    if propiedad is not None:
        v.update(propiedad=propiedad.titulo, codigo=propiedad.codigo or "", comuna=propiedad.comuna,
                 precio=precio(propiedad.precio, propiedad.moneda))
        if propiedad.publicada and request is not None:
            v["enlace"] = request.build_absolute_uri(reverse("portal:ficha", args=[propiedad.codigo]))
    return {variable: valor for variable, valor in v.items() if valor}
