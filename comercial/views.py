from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from actividades.forms import ActividadForm, ProgramarForm
from contactos.models import Contacto
from core.permisos import crm_requerido
from documentos.forms import DocumentoForm
from propiedades.models import Propiedad

from . import indicadores as ind
from .forms import (
    AsignarPropiedadForm,
    EtapaForm,
    FiltroOportunidadesForm,
    OfertaForm,
    OperacionForm,
    OportunidadForm,
    PerdidaForm,
    PeriodoForm,
    RespuestaOfertaForm,
    filtro_texto,
)
from .models import ESTADOS_NO_OFRECIBLES, Oferta, Operacion, Oportunidad

# Pestañas de la lista (?etapa=...) -> etapas que muestra cada una.
VISTAS = {
    "abiertas": Oportunidad.ABIERTAS,
    **{e.value: (e.value,) for e in Oportunidad.Etapa},
    "todas": tuple(Oportunidad.Etapa.values),
}


def _errores(request, e):
    """Muestra con messages cada error de un ValidationError."""
    for mensaje in e.messages:
        messages.error(request, mensaje)


@crm_requerido
def lista(request):
    vista = request.GET.get("etapa", "abiertas")
    if vista not in VISTAS:
        vista = "abiertas"
    filtros = FiltroOportunidadesForm(request.GET or None)
    oportunidades = Oportunidad.objects.select_related("contacto", "propiedad").filter(etapa__in=VISTAS[vista])
    if filtros.is_valid():
        if filtros.cleaned_data["q"]:
            oportunidades = filtro_texto(oportunidades, filtros.cleaned_data["q"].strip())
        if filtros.cleaned_data["origen"]:
            oportunidades = oportunidades.filter(origen=filtros.cleaned_data["origen"])
    # Cuántas hay en cada etapa (para los números de las pestañas).
    conteo = dict(Oportunidad.objects.order_by().values_list("etapa").annotate(n=Count("id")))
    pestanas = [{"clave": e.value, "nombre": e.label, "total": conteo.get(e.value, 0)} for e in Oportunidad.Etapa]
    pagina = Paginator(oportunidades.order_by("-creado", "-id"), 25).get_page(request.GET.get("page"))
    return render(request, "comercial/oportunidad_lista.html", {
        "pagina": pagina, "vista": vista, "pestanas": pestanas,
        "n_abiertas": sum(conteo.get(e, 0) for e in Oportunidad.ABIERTAS),
        "q": request.GET.get("q", ""), "origen": request.GET.get("origen", ""),
        "origenes": Oportunidad.Origen.choices,
    })


@crm_requerido
def crear(request):
    # ?contacto=<id> o ?propiedad=<id> dejan elegido ese dato (botón «Nueva» de las fichas).
    inicial = {k: request.GET[k] for k in ("contacto", "propiedad") if request.GET.get(k, "").isdigit()}
    form = OportunidadForm(request.POST or None, initial=inicial)
    if request.method == "POST" and form.is_valid():
        op = form.save()  # el origen por defecto es «Ingreso manual»
        op._registrar("Oportunidad creada manualmente.")
        messages.success(request, "Oportunidad creada.")
        return redirect(op)
    return render(request, "comercial/oportunidad_form.html", {"form": form, "titulo": "Nueva oportunidad"})


@crm_requerido
def detalle(request, pk):
    op = get_object_or_404(Oportunidad.objects.select_related("contacto", "propiedad", "propiedad__propietario"), pk=pk)
    otras_abiertas = []
    if op.propiedad_id:
        otras_abiertas = (Oportunidad.objects.filter(propiedad=op.propiedad, etapa__in=Oportunidad.ABIERTAS)
                          .exclude(pk=op.pk).select_related("contacto"))
    return render(request, "comercial/oportunidad_detalle.html", {
        "op": op,
        # Pasos del embudo que se muestran en la ficha (la pérdida se muestra aparte).
        "pasos": [Oportunidad.Etapa.NUEVA, Oportunidad.Etapa.CONTACTADO, Oportunidad.Etapa.VISITA,
                  Oportunidad.Etapa.NEGOCIACION, Oportunidad.Etapa.GANADA],
        "form_etapa": EtapaForm(initial={"etapa": op.etapa}),
        "form_perdida": PerdidaForm(),
        "form_propiedad": AsignarPropiedadForm(oportunidad=op),
        "otras_abiertas": otras_abiertas,
        "ofertas": op.ofertas.all(),
        "form_oferta": OfertaForm(initial={"moneda": op.propiedad.moneda if op.propiedad_id else "CLP"}),
        # Para los parciales de historial y de documentos (de la operación):
        "objeto": op,
        "destino": "oportunidad",
        "actividades": op.actividades.select_related("contacto", "propiedad")[:80],
        "form_actividad": ActividadForm(),
        "form_programar": ProgramarForm(fijo="oportunidad"),
        "form_documento": DocumentoForm(),
    })


@crm_requerido
@require_POST
def cambiar_etapa(request, pk):
    op = get_object_or_404(Oportunidad, pk=pk)
    form = EtapaForm(request.POST)
    if not form.is_valid():
        if "motivo" in form.errors:
            messages.error(request, "El motivo no puede superar los 500 caracteres.")
        else:
            messages.error(request, "Etapa no válida.")
        return redirect(op)
    try:
        if op.cambiar_etapa(form.cleaned_data["etapa"], form.cleaned_data["motivo"]):
            messages.success(request, f"Etapa actualizada a «{op.get_etapa_display()}».")
    except ValidationError as e:
        _errores(request, e)
    return redirect(op)


@crm_requerido
@require_POST
def perder(request, pk):
    op = get_object_or_404(Oportunidad, pk=pk)
    motivo = request.POST.get("motivo", "").strip()
    if len(motivo) > 500:
        messages.error(request, "El motivo no puede superar los 500 caracteres.")
        return redirect(op)
    try:
        op.perder(motivo)
        messages.success(request, "Oportunidad marcada como perdida.")
    except ValidationError as e:
        _errores(request, e)
    return redirect(op)


@crm_requerido
@require_POST
def asignar_propiedad(request, pk):
    op = get_object_or_404(Oportunidad, pk=pk)
    form = AsignarPropiedadForm(request.POST, oportunidad=op)
    if not form.is_valid():
        messages.error(request, "Elija una propiedad válida.")
        return redirect(op)
    try:
        op.asignar_propiedad(form.cleaned_data["propiedad"])
        messages.success(request, "Propiedad asignada.")
    except ValidationError as e:
        _errores(request, e)
    return redirect(op)


# ---------------------------------------------------------------------------
# Ofertas y contraofertas
# ---------------------------------------------------------------------------

@crm_requerido
@require_POST
def oferta_registrar(request, pk):
    op = get_object_or_404(Oportunidad, pk=pk)
    # La oportunidad se fija en el servidor.
    form = OfertaForm(request.POST, instance=Oferta(oportunidad=op))
    if form.is_valid():
        try:
            form.instance.registrar()
            messages.success(request, f"{form.instance.get_tipo_display()} registrada.")
        except ValidationError as e:
            _errores(request, e)
    else:
        for errores in form.errors.values():
            for e in errores:
                messages.error(request, e)
    return redirect(op.get_absolute_url() + "#ofertas")


@crm_requerido
@require_POST
def oferta_responder(request, pk):
    oferta = get_object_or_404(Oferta.objects.select_related("oportunidad"), pk=pk)
    form = RespuestaOfertaForm(request.POST)
    try:
        if not form.is_valid():
            raise ValidationError("Respuesta no válida.")
        oferta.responder(form.cleaned_data["respuesta"])
        messages.success(request, f"Respuesta registrada: {oferta.get_respuesta_display().lower()}.")
    except ValidationError as e:
        _errores(request, e)
    return redirect(oferta.oportunidad.get_absolute_url() + "#ofertas")


# ---------------------------------------------------------------------------
# Cruce de propiedades
# ---------------------------------------------------------------------------

@crm_requerido
@require_POST
def crear_desde_cruce(request):
    """Abre una oportunidad (origen «cruce») entre un interesado y una propiedad."""
    contacto = get_object_or_404(Contacto, pk=request.POST.get("contacto") or 0)
    propiedad = get_object_or_404(Propiedad, pk=request.POST.get("propiedad") or 0)
    existente = Oportunidad.objects.filter(contacto=contacto, propiedad=propiedad,
                                           etapa__in=Oportunidad.ABIERTAS).first()
    if existente:
        messages.info(request, "Ya existe una oportunidad abierta entre ambos.")
        return redirect(existente)
    no_se_puede = (not contacto.es_interesado or propiedad.estado in ESTADOS_NO_OFRECIBLES
                   or propiedad.propietario_id == contacto.pk)
    if no_se_puede:
        messages.error(request, "No se puede abrir una oportunidad entre este contacto y esta propiedad.")
        # Se vuelve a la ficha desde la que se pidió.
        return redirect(propiedad if request.POST.get("volver") == "propiedad" else contacto)
    op = Oportunidad.objects.create(contacto=contacto, propiedad=propiedad, origen=Oportunidad.Origen.CRUCE)
    op._registrar("Oportunidad creada desde el cruce de propiedades.")
    messages.success(request, f"Oportunidad creada con {contacto} por {propiedad.codigo}.")
    return redirect(op)


# ---------------------------------------------------------------------------
# Operaciones y cierre
# ---------------------------------------------------------------------------

@crm_requerido
def cerrar(request, pk):
    """Registrar el cierre: la oportunidad pasa a ganada y la propiedad, sola, a vendida o arrendada.
    El precio se propone desde la oferta aceptada; la comisión se calcula con el encargo vigente."""
    op = get_object_or_404(Oportunidad.objects.select_related("propiedad", "contacto"), pk=pk)
    if not op.abierta or not op.propiedad_id:
        messages.error(request, "Solo se cierra una oportunidad abierta y con propiedad.")
        return redirect(op)
    operacion = Operacion(oportunidad=op, propiedad=op.propiedad, tipo=op.propiedad.operacion)
    aceptada = op.ofertas.filter(respuesta=Oferta.Respuesta.ACEPTADA).order_by("-fecha", "-id").first()
    precio = aceptada.monto if aceptada else op.propiedad.precio
    moneda = aceptada.moneda if aceptada else op.propiedad.moneda
    encargo = operacion.encargo_del_cierre
    if encargo is None:
        messages.error(request, "Para registrar el cierre, la propiedad debe tener un encargo de corretaje vigente "
                                "con su % de comisión. Regístrelo en la ficha de la propiedad.")
        return redirect(op)
    form = OperacionForm(request.POST or None, instance=operacion, initial={"precio_final": precio, "moneda": moneda})
    if request.method == "POST" and form.is_valid():
        try:
            form.instance.cerrar()
        except ValidationError as e:
            _errores(request, e)
            return redirect(op)
        otras = Oportunidad.objects.filter(propiedad=op.propiedad, etapa__in=Oportunidad.ABIERTAS).count()
        messages.success(request, f"¡Cierre registrado! {op.propiedad.codigo} quedó "
                                  f"{op.propiedad.get_estado_display().lower()} y se retiró del portal.")
        if otras:
            messages.warning(request, f"Hay {otras} oportunidad(es) abiertas por esta propiedad. Puede cerrarlas "
                                      "como perdidas con el botón «Cerrar las demás como perdidas».")
        return redirect(op)
    return render(request, "comercial/operacion_form.html", {
        "form": form, "op": op, "aceptada": aceptada, "encargo": encargo, "titulo": "Registrar cierre",
    })


@crm_requerido
def operacion_editar(request, pk):
    operacion = get_object_or_404(Operacion.objects.select_related("oportunidad", "propiedad"), pk=pk)
    op = operacion.oportunidad
    if operacion.estado != Operacion.Estado.VIGENTE:
        messages.error(request, "La operación está anulada.")
        return redirect(op)
    anterior = operacion.resumen()
    encargo = operacion.encargo_del_cierre
    form = OperacionForm(request.POST or None, instance=operacion)
    if request.method == "POST" and form.is_valid():
        # Sin encargo (operaciones antiguas) se conserva la comisión que ya tenía
        if encargo and ("precio_final" in form.changed_data or "moneda" in form.changed_data):
            operacion.calcular_comision()
        form.save()
        if operacion.resumen() != anterior:
            op._registrar(f"Operación actualizada: {operacion.resumen()}.")
        messages.success(request, "Operación actualizada.")
        return redirect(op.get_absolute_url() + "#operacion")
    return render(request, "comercial/operacion_form.html", {
        "form": form, "op": op, "operacion": operacion, "encargo": encargo, "titulo": "Editar operación",
    })


@crm_requerido
@require_POST
def operacion_anular(request, pk):
    operacion = get_object_or_404(Operacion.objects.select_related("oportunidad", "propiedad"), pk=pk)
    try:
        operacion.anular(request.POST.get("motivo", "")[:500])
        messages.success(request, "Operación anulada. La oportunidad volvió a negociación y la propiedad quedó "
                                  "en borrador: publíquela de nuevo cuando corresponda.")
    except ValidationError as e:
        _errores(request, e)
    return redirect(operacion.oportunidad)


# ---------------------------------------------------------------------------
# Indicadores y exportación CSV
# ---------------------------------------------------------------------------

def _periodo(request):
    """Período de ?desde=&hasta=. Por defecto, desde el 1 de enero hasta hoy."""
    hoy = timezone.localdate()
    defecto = {"desde": hoy.replace(month=1, day=1), "hasta": hoy}
    form = PeriodoForm(request.GET or None, initial=defecto)
    if request.GET and form.is_valid():
        return form, form.cleaned_data["desde"], form.cleaned_data["hasta"]
    if not request.GET:
        form = PeriodoForm(initial=defecto)
    return form, defecto["desde"], defecto["hasta"]


@crm_requerido
def indicadores(request):
    form, desde, hasta = _periodo(request)
    return render(request, "comercial/indicadores.html", {
        "form": form, "desde": desde, "hasta": hasta, "i": ind.calcular(desde, hasta),
    })


@crm_requerido
def exportar(request, tipo):
    _, desde, hasta = _periodo(request)
    sufijo = f"{desde:%Y%m%d}-{hasta:%Y%m%d}"
    if tipo == "oportunidades":
        encabezados, filas = ind.csv_oportunidades(desde, hasta)
    elif tipo == "operaciones":
        encabezados, filas = ind.csv_operaciones(desde, hasta)
    elif tipo == "propiedades":
        encabezados, filas = ind.csv_propiedades()
        sufijo = f"{timezone.localdate():%Y%m%d}"
    else:
        raise Http404("Exportación no disponible.")
    return ind.respuesta_csv(f"{tipo}_{sufijo}.csv", encabezados, filas)


@crm_requerido
@require_POST
def cerrar_otras(request, pk):
    """Cierra como perdidas las demás oportunidades abiertas por la propiedad de una
    operación vigente. Requiere confirmación explícita."""
    operacion = get_object_or_404(Operacion.objects.select_related("oportunidad", "propiedad"), pk=pk)
    if request.POST.get("confirmar") != "si":
        messages.error(request, "Debe confirmar la acción.")
        return redirect(operacion.oportunidad)
    try:
        n = operacion.cerrar_otras_como_perdidas()
        messages.success(request, f"{n} oportunidad(es) cerrada(s) como perdida(s)." if n
                         else "No había otras oportunidades abiertas.")
    except ValidationError as e:
        _errores(request, e)
    return redirect(operacion.oportunidad)
