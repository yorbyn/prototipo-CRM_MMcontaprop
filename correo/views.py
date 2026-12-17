from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from comercial.models import Oportunidad
from contactos.models import Contacto
from core.permisos import crm_requerido
from propiedades.models import Propiedad

from .avisos import reenviar
from .envio import correo_en_consola, enviados_hoy, enviar
from .forms import PlantillaAvisoForm, PlantillaForm, RedactarForm
from .models import VARIABLES, Mensaje, PlantillaCorreo, reemplazar, valores_para, variables_sin_dato
from .textos_avisos import AVISOS
from .variables import EJEMPLOS, panel_de_correo, panel_de_plantilla


def _contexto_envio(datos):
    """Contacto, propiedad y oportunidad del correo, leídos de ?contacto=, ?propiedad= u ?oportunidad=.
    Si viene una oportunidad, el contacto y la propiedad son los de ella."""
    def obtener(modelo, clave):
        valor = datos.get(clave, "")
        return get_object_or_404(modelo, pk=valor) if str(valor).isdigit() else None

    oportunidad = obtener(Oportunidad, "oportunidad")
    if oportunidad is not None:
        return oportunidad.contacto, oportunidad.propiedad, oportunidad
    return obtener(Contacto, "contacto"), obtener(Propiedad, "propiedad"), None


def _revisar_variables(form, valores):
    """Marca error en el campo que tenga variables mal escritas o sin dato. Así no le llegan al cliente."""
    for campo in ("asunto", "cuerpo"):
        faltan = variables_sin_dato(form.cleaned_data[campo], valores)
        if faltan:
            form.add_error(campo, "Sin dato o mal escritas: " + ", ".join("{" + v + "}" for v in faltan)
                           + ". Corríjalas o bórrelas para enviar el correo.")


@crm_requerido
def redactar(request):
    datos = request.POST if request.method == "POST" else request.GET
    contacto, propiedad, oportunidad = _contexto_envio(datos)
    plantilla = PlantillaCorreo.para_contactos().filter(clave=datos.get("plantilla", "")).first()

    if request.method == "POST":
        form = RedactarForm(request.POST, contacto_fijo=contacto)
        if form.is_valid():
            destinatario = contacto or form.cleaned_data["contacto"]
            valores = valores_para(destinatario, propiedad, request)
            _revisar_variables(form, valores)
        if form.is_valid():
            try:
                mensaje = enviar(contacto=destinatario, propiedad=propiedad, oportunidad=oportunidad,
                                 plantilla=plantilla,
                                 asunto=reemplazar(form.cleaned_data["asunto"], valores),
                                 cuerpo=reemplazar(form.cleaned_data["cuerpo"], valores))
            except ValidationError as e:
                for error in e.messages:
                    messages.error(request, error)
            else:
                if mensaje.estado == Mensaje.Estado.ENVIADO:
                    messages.success(request, f"Correo enviado a {mensaje.para}. Quedó en el historial.")
                    # Se vuelve a la ficha desde la que se escribió.
                    if oportunidad:
                        ficha = oportunidad
                    elif propiedad and datos.get("volver") == "propiedad":
                        ficha = propiedad
                    else:
                        ficha = destinatario
                    return redirect(ficha.get_absolute_url() + "#historial")
                messages.error(request, "No se pudo enviar el correo. Revise la configuración de Gmail "
                                        "y la conexión. El detalle quedó en «Correos enviados».")
    else:
        # Al elegir una plantilla, el asunto y el cuerpo se llenan con los datos que ya se conocen.
        inicial = {}
        if plantilla is not None:
            valores = valores_para(contacto, propiedad, request)
            inicial = {"asunto": reemplazar(plantilla.asunto, valores), "cuerpo": reemplazar(plantilla.cuerpo, valores)}
        form = RedactarForm(initial=inicial, contacto_fijo=contacto)

    valores = valores_para(contacto, propiedad, request)
    return render(request, "correo/redactar.html", {
        "form": form, "contacto": contacto, "propiedad": propiedad, "oportunidad": oportunidad,
        "plantilla": plantilla, "plantillas": PlantillaCorreo.para_contactos(),
        "valores": valores, "panel": panel_de_correo(VARIABLES, valores, con_contacto=contacto is not None),
        "volver": datos.get("volver", ""), "en_consola": correo_en_consola(),
    })


@crm_requerido
def enviados(request):
    pagina = Paginator(Mensaje.objects.select_related("contacto", "propiedad", "solicitud", "oportunidad"),
                       30).get_page(request.GET.get("page"))
    return render(request, "correo/mensaje_lista.html", {
        "pagina": pagina, "hoy": enviados_hoy(), "en_consola": correo_en_consola(),
        "correo_avisos": settings.CORREO_AVISOS,
    })


@crm_requerido
@require_POST
def reenviar_aviso(request, pk):
    """Reintenta un aviso automático que no se pudo enviar."""
    mensaje = get_object_or_404(Mensaje, pk=pk, es_aviso=True, estado=Mensaje.Estado.ERROR)
    if reenviar(mensaje):
        messages.success(request, f"Aviso reenviado a {mensaje.para}.")
    else:
        messages.error(request, "El aviso volvió a fallar. Revise la configuración de Gmail y la conexión.")
    return redirect("correo:enviados")


@crm_requerido
def plantillas(request):
    return render(request, "correo/plantilla_lista.html", {
        "plantillas": PlantillaCorreo.para_contactos(),
        "avisos": [PlantillaCorreo.de_aviso(clave) for clave in AVISOS],
    })


def _ejemplos(variables):
    """Datos inventados para la vista previa, solo de las variables que admite la plantilla."""
    return {variable: EJEMPLOS[variable] for variable in variables}


@crm_requerido
def plantilla_editar(request, pk=None):
    """Crea una plantilla (sin pk) o edita una existente."""
    plantilla = get_object_or_404(PlantillaCorreo.para_contactos(), pk=pk) if pk else PlantillaCorreo()
    form = PlantillaForm(request.POST or None, instance=plantilla)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Plantilla guardada.")
        return redirect("correo:plantillas")
    return render(request, "correo/plantilla_form.html", {
        "form": form, "plantilla": plantilla, "panel": panel_de_plantilla(VARIABLES), "valores": _ejemplos(VARIABLES),
    })


@crm_requerido
def plantilla_aviso(request, clave):
    """Edita la plantilla de un aviso automático. Se guarda en la base la primera vez que se edita."""
    if clave not in AVISOS:
        raise Http404("No existe ese aviso automático.")
    plantilla = PlantillaCorreo.de_aviso(clave)
    form = PlantillaAvisoForm(request.POST or None, instance=plantilla)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Plantilla del aviso guardada.")
        return redirect("correo:plantillas")
    return render(request, "correo/plantilla_form.html", {
        "form": form, "plantilla": plantilla, "panel": panel_de_plantilla(plantilla.variables),
        "valores": _ejemplos(plantilla.variables), "es_aviso": True,
    })
