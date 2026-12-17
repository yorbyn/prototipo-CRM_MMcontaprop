from datetime import datetime, time, timedelta

from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Count
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .permisos import crm_requerido, tiene_acceso_crm


def iniciar_sesion(request):
    # "next" es la página del CRM que se quería abrir antes de iniciar sesión.
    siguiente = request.POST.get("next") or request.GET.get("next", "")
    if not url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
        siguiente = ""  # solo se vuelve a páginas de este mismo sitio

    if request.user.is_authenticated and tiene_acceso_crm(request.user):
        return redirect(siguiente or "core:dashboard")

    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.get_user()
        if tiene_acceso_crm(usuario):
            login(request, usuario)
            return redirect(siguiente or "core:dashboard")
        form.add_error(None, "Este usuario no tiene acceso al CRM.")
    return render(request, "core/login.html", {"form": form, "next": siguiente})


@require_POST
def cerrar_sesion(request):
    logout(request)
    return redirect("core:login")


@crm_requerido
def dashboard(request):
    """Inicio del CRM: lo que hay que atender hoy y un resumen de cada área."""
    # Se importan aquí para que core no dependa de las demás apps al cargar.
    from actividades.models import Actividad
    from captacion.models import Encargo, SolicitudCaptacion
    from comercial.models import Oportunidad
    from propiedades.models import Propiedad

    hoy = timezone.localdate()
    fin_del_dia = timezone.make_aware(datetime.combine(hoy, time.max))
    # Visitas y tareas pendientes hasta el final de hoy (incluye las vencidas).
    agenda = (Actividad.objects.agenda().filter(fecha__lte=fin_del_dia)
              .select_related("contacto", "propiedad").order_by("fecha"))
    solicitudes = SolicitudCaptacion.objects.filter(estado=SolicitudCaptacion.Estado.PENDIENTE)
    # Encargos de propiedades publicadas que vencen en los próximos 30 días.
    por_vencer = (Encargo.objects.filter(propiedad__estado=Propiedad.Estado.DISPONIBLE,
                                         fecha_vencimiento__gte=hoy,
                                         fecha_vencimiento__lte=hoy + timedelta(days=30))
                  .select_related("propiedad").order_by("fecha_vencimiento"))
    abiertas = Oportunidad.objects.filter(etapa__in=Oportunidad.ABIERTAS)
    por_etapa = {fila["etapa"]: fila["total"] for fila in abiertas.values("etapa").annotate(total=Count("id"))}

    return render(request, "core/dashboard.html", {
        "n_publicadas": Propiedad.objects.filter(estado=Propiedad.Estado.DISPONIBLE).count(),
        "n_abiertas": abiertas.count(),
        "n_solicitudes": solicitudes.count(),
        "n_agenda": agenda.count(),
        "agenda": agenda[:8],
        "solicitudes": solicitudes.select_related("tipo").order_by("-id")[:5],
        "por_vencer": por_vencer[:8],
        "etapas": [(etiqueta, por_etapa.get(valor, 0), valor) for valor, etiqueta in Oportunidad.Etapa.choices
                   if valor in Oportunidad.ABIERTAS],
    })
