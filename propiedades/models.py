from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from core.models import Auditado
from core.validators import EXTENSIONES_FOTO, TamanoMaximoValidator, almacenamiento_privado, nombre_aleatorio


class Region(models.Model):
    """Región de Chile. Se cargan al migrar desde datos_chile.py (lista oficial incluida)."""
    codigo = models.CharField("código", max_length=2, primary_key=True)
    nombre = models.CharField("nombre", max_length=80)
    orden = models.PositiveSmallIntegerField("orden de norte a sur", default=0)

    class Meta:
        ordering = ["orden", "codigo"]
        verbose_name = "región"
        verbose_name_plural = "regiones"

    def __str__(self):
        return self.nombre


class Comuna(models.Model):
    """Comuna de Chile. La clave es el nombre sin tildes ni mayúsculas («Ñuñoa» -> «nunoa»),
    así se encuentra aunque se escriba distinto."""
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="comunas", verbose_name="región")
    nombre = models.CharField("nombre", max_length=80)
    clave = models.SlugField("clave", max_length=80, unique=True, editable=False)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "comuna"
        verbose_name_plural = "comunas"

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        self.clave = slugify(self.nombre)
        super().save(*args, **kwargs)


def buscar_comuna(nombre):
    """La comuna con ese nombre, sin importar tildes ni mayúsculas, o None si no existe."""
    clave = slugify(nombre or "")
    return Comuna.objects.select_related("region").filter(clave=clave).first() if clave else None


def comunas_agrupadas(vacio="Elige una comuna"):
    """Opciones para un <select>: las comunas agrupadas por región, de norte a sur."""
    regiones = Region.objects.prefetch_related("comunas")
    return [("", vacio)] + [(r.nombre, [(c.nombre, c.nombre) for c in r.comunas.all()]) for r in regiones]


def asignar_comuna(obj, obligatoria=True):
    """Deja en obj (propiedad o solicitud) la comuna con su nombre oficial y su región.
    Con obligatoria=True, si la comuna no existe avisa con un error en el formulario."""
    comuna = buscar_comuna(obj.comuna)
    if comuna:
        obj.comuna, obj.region = comuna.nombre, comuna.region
    elif obligatoria:
        raise ValidationError({"comuna": "Elige una comuna de la lista."})
    else:
        obj.region = None


class TipoPropiedad(models.Model):
    """Catálogo de tipos de inmueble (Casa, Departamento...) que mantiene la administradora.

    La clave se genera sola desde el nombre ("Local comercial" -> "local-comercial") y no
    cambia aunque después se edite el nombre: es lo que guardan las propiedades.
    """
    clave = models.SlugField("clave", max_length=30, primary_key=True, editable=False)
    nombre = models.CharField("nombre", max_length=50, unique=True)
    activo = models.BooleanField("activo", default=True,
                                 help_text="Los tipos inactivos no se ofrecen al crear propiedades ni en el portal.")

    class Meta:
        ordering = ["nombre"]
        verbose_name = "tipo de propiedad"
        verbose_name_plural = "tipos de propiedad"

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        if not self.clave:
            self.clave = slugify(self.nombre)[:30]
        super().save(*args, **kwargs)

    @property
    def en_uso(self):
        return self.propiedades.exists() or self.preferencias.exists() or self.solicitudes.exists()


class Propiedad(Auditado):
    class Operacion(models.TextChoices):
        VENTA = "venta", "Venta"
        ARRIENDO = "arriendo", "Arriendo"

    class ModalidadArriendo(models.TextChoices):
        PERMANENTE = "permanente", "Permanente / largo plazo"
        TEMPORAL = "temporal", "Temporal"

    class Moneda(models.TextChoices):
        CLP = "CLP", "Pesos (CLP)"
        UF = "UF", "UF"

    class Estado(models.TextChoices):
        BORRADOR = "borrador", "Borrador"
        DISPONIBLE = "disponible", "Disponible (publicada)"
        ARRENDADA = "arrendada", "Arrendada"
        VENDIDA = "vendida", "Vendida"
        ANULADA = "anulada", "Anulada"

    # --- Identificación ---
    codigo = models.CharField("código", max_length=12, unique=True, null=True, editable=False)
    titulo = models.CharField("título comercial", max_length=120,
                              help_text="Ej.: Casa amplia con patio en sector norte")
    tipo = models.ForeignKey(TipoPropiedad, on_delete=models.PROTECT, related_name="propiedades",
                             verbose_name="tipo de inmueble")
    operacion = models.CharField("operación", max_length=10, choices=Operacion.choices)
    modalidad_arriendo = models.CharField("modalidad de arriendo", max_length=12,
                                          choices=ModalidadArriendo.choices, blank=True)

    # --- Precio ---
    precio = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True,
                                 validators=[MinValueValidator(1)],
                                 help_text="Obligatorio para publicar.")
    moneda = models.CharField(max_length=3, choices=Moneda.choices, default=Moneda.CLP)

    # --- Características ---
    descripcion = models.TextField("descripción comercial", blank=True)
    dormitorios = models.PositiveSmallIntegerField(null=True, blank=True)
    banos = models.PositiveSmallIntegerField("baños", null=True, blank=True)
    estacionamientos = models.PositiveSmallIntegerField(null=True, blank=True)
    superficie_util = models.DecimalField("superficie útil (m²)", max_digits=10, decimal_places=2,
                                          null=True, blank=True, validators=[MinValueValidator(1)])
    superficie_total = models.DecimalField("superficie total (m²)", max_digits=10, decimal_places=2,
                                           null=True, blank=True, validators=[MinValueValidator(1)])
    caracteristicas = models.TextField("otras características", blank=True,
                                       help_text="Una por línea. Ej.: Bodega, Logia, Piscina.")
    video_url = models.URLField("enlace de video (opcional)", blank=True)

    # --- Ubicación ---
    comuna = models.CharField(max_length=80, help_text="Se muestra en el portal.")
    # La región no se elige: sale de la comuna al guardar (ver asignar_comuna).
    region = models.ForeignKey(Region, on_delete=models.PROTECT, null=True, blank=True, editable=False,
                               related_name="propiedades", verbose_name="región")
    sector_publico = models.CharField("referencia pública", max_length=120, blank=True,
                                      help_text="Se muestra en el portal. Ej.: Cerca de av. principal. "
                                                "No escribir la dirección exacta.")
    direccion_exacta = models.CharField("dirección exacta (privada)", max_length=200,
                                        help_text="Nunca se muestra en el portal.")

    # --- Relaciones privadas ---
    propietario = models.ForeignKey("contactos.Contacto", on_delete=models.PROTECT,
                                    related_name="propiedades")
    arrendatario = models.ForeignKey("contactos.Contacto", on_delete=models.SET_NULL,
                                     related_name="arriendos", null=True, blank=True,
                                     help_text="Arrendatario actual, si corresponde.")

    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.BORRADOR)
    publicada_desde = models.DateTimeField("publicada desde", null=True, blank=True, editable=False,
                                           help_text="Primera publicación en el portal (para días en mercado).")

    class Meta:
        ordering = ["-actualizado"]
        verbose_name = "propiedad"
        verbose_name_plural = "propiedades"

    def __str__(self):
        return f"{self.codigo or 'Nueva'} · {self.titulo}"

    def get_absolute_url(self):
        return reverse("propiedades:propiedad_detalle", args=[self.pk])

    @property
    def publicada(self):
        return self.estado == self.Estado.DISPONIBLE

    @property
    def foto_principal(self):
        fotos = list(self.fotos.all())
        return fotos[0] if fotos else None

    def tiene_fotos_de_solicitud(self):
        """Fotos privadas enviadas por el propietario en la solicitud de captación;
        pasan a la galería pública al publicar."""
        from captacion.models import fotos_solicitud_pendientes
        return fotos_solicitud_pendientes(self).exists()

    def errores_para_publicar(self):
        """Lista de motivos que impiden pasar la propiedad a 'disponible'."""
        errores = []
        if not self.precio:
            errores.append("Debe registrar un precio antes de publicar.")
        if not self.descripcion.strip():
            errores.append("Debe escribir una descripción comercial antes de publicar.")
        if not self.pk or not (self.fotos.exists() or self.tiene_fotos_de_solicitud()):
            errores.append("Debe subir al menos una fotografía antes de publicar.")
        if self.encargo_vigente is None:
            errores.append("Debe registrar un encargo de corretaje vigente (con su % de comisión) antes de publicar.")
        return errores

    @property
    def encargo_vigente(self):
        """Encargo de corretaje que cubre la fecha de hoy, o None."""
        if not self.pk:
            return None
        hoy = timezone.localdate()
        return self.encargos.filter(fecha_inicio__lte=hoy, fecha_vencimiento__gte=hoy).first()

    def clean(self):
        asignar_comuna(self)
        if self.operacion == self.Operacion.ARRIENDO and not self.modalidad_arriendo:
            raise ValidationError({"modalidad_arriendo": "Indica si el arriendo es permanente o temporal."})
        if self.operacion == self.Operacion.VENTA:
            self.modalidad_arriendo = ""
        if self.estado == self.Estado.DISPONIBLE:
            errores = self.errores_para_publicar()
            if errores:
                raise ValidationError(errores)

    def save(self, *args, **kwargs):
        asignar_comuna(self, obligatoria=False)
        # La primera vez que se publica se guarda la fecha (para calcular los días en mercado).
        if self.estado == self.Estado.DISPONIBLE and self.publicada_desde is None:
            self.publicada_desde = timezone.now()
        super().save(*args, **kwargs)
        # El código (MM-0001) usa el id, que recién existe después de guardar la primera vez.
        if not self.codigo:
            self.codigo = f"MM-{self.pk:04d}"
            super().save(update_fields=["codigo"])


def ruta_foto(instancia, nombre):
    return f"propiedades/{instancia.propiedad_id}/{nombre_aleatorio(nombre)}"


class FotoPropiedad(models.Model):
    """Fotografía pública de una propiedad (se sirve desde MEDIA)."""
    propiedad = models.ForeignKey(Propiedad, on_delete=models.CASCADE, related_name="fotos")
    imagen = models.ImageField(
        upload_to=ruta_foto,
        validators=[FileExtensionValidator(EXTENSIONES_FOTO), TamanoMaximoValidator(settings.MAX_FOTO_MB)],
    )
    es_principal = models.BooleanField("foto principal", default=False)
    orden = models.PositiveSmallIntegerField(default=0)
    subida = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-es_principal", "orden", "id"]
        verbose_name = "fotografía"


def ruta_comprobante(instancia, nombre):
    return f"comprobantes/{instancia.propiedad_id}/{nombre_aleatorio(nombre)}"


class ValorUF(models.Model):
    """Valor de la UF en pesos para un día. Se guarda para no consultar la API en cada página
    y para seguir mostrando la conversión si la API no responde (ver propiedades/uf.py)."""
    fecha = models.DateField("fecha", unique=True)
    valor = models.DecimalField("valor en pesos", max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "valor de la UF"
        verbose_name_plural = "valores de la UF"

    def __str__(self):
        return f"UF {self.fecha:%d-%m-%Y}: $ {self.valor}"


class ComprobantePago(Auditado):
    """Comprobante de pago de una propiedad (arriendo, gastos comunes, contribuciones...).
    La imagen es privada: se guarda fuera de media/ y solo se ve o descarga desde el CRM."""
    propiedad = models.ForeignKey(Propiedad, on_delete=models.CASCADE, related_name="comprobantes")
    nombre = models.CharField("nombre", max_length=150, help_text="Ej.: Arriendo marzo 2026")
    fecha = models.DateField("fecha", default=timezone.localdate)
    imagen = models.ImageField(
        "imagen del comprobante",
        upload_to=ruta_comprobante,
        storage=almacenamiento_privado,
        validators=[FileExtensionValidator(EXTENSIONES_FOTO), TamanoMaximoValidator(settings.MAX_FOTO_MB)],
    )

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name = "comprobante de pago"
        verbose_name_plural = "comprobantes de pago"

    def __str__(self):
        return f"{self.nombre} ({self.fecha:%d-%m-%Y})"
