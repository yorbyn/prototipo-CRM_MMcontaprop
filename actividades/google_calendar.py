"""Copia las visitas y tareas programadas al Google Calendar de la empresa.

Usa una cuenta de servicio de Google (un "usuario robot" con su .json de credenciales)
que tiene permiso para editar el calendario indicado en GOOGLE_CALENDAR_ID. Las credenciales
se leen de GOOGLE_CREDENCIALES_JSON en el .env.

Regla: el CRM nunca depende de Google. Si no está configurado, no se hace nada; si Google
falla, la actividad igual queda guardada en el CRM y la vista muestra un aviso.
"""
import json
import logging
from datetime import timedelta

from django.conf import settings

logger = logging.getLogger(__name__)

PERMISOS = ["https://www.googleapis.com/auth/calendar.events"]
DURACION = timedelta(hours=1)
ZONA_HORARIA = "America/Santiago"


def activo():
    """True si el .env trae el ID del calendario y las credenciales."""
    return bool(settings.GOOGLE_CALENDAR_ID) and bool(settings.GOOGLE_CREDENCIALES_JSON)


def _servicio():
    # Se importan aquí para que el resto del CRM funcione aunque falten las librerías.
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    # El .env trae el JSON de la cuenta de servicio en una sola línea; json.loads lo vuelve diccionario.
    info = json.loads(settings.GOOGLE_CREDENCIALES_JSON)
    credenciales = service_account.Credentials.from_service_account_info(info, scopes=PERMISOS)
    return build("calendar", "v3", credentials=credenciales, cache_discovery=False)


def _datos_evento(actividad):
    """Título, detalle y horario del evento. No incluye la dirección exacta (dato privado)."""
    titulo = f"{actividad.get_tipo_display()}: {actividad.descripcion[:60]}"
    if actividad.estado == actividad.Estado.REALIZADA:
        titulo = f"✔ {titulo}"
    elif actividad.estado == actividad.Estado.CANCELADA:
        titulo = f"✖ {titulo}"

    detalle = [actividad.descripcion]
    if actividad.propiedad:
        detalle.append(f"Propiedad: {actividad.propiedad.codigo} · {actividad.propiedad.titulo}")
    if actividad.contacto:
        telefono = f" · {actividad.contacto.telefono}" if actividad.contacto.telefono else ""
        detalle.append(f"Contacto: {actividad.contacto.nombre}{telefono}")

    return {
        "summary": titulo,
        "description": "\n".join(detalle),
        "start": {"dateTime": actividad.fecha.isoformat(), "timeZone": ZONA_HORARIA},
        "end": {"dateTime": (actividad.fecha + DURACION).isoformat(), "timeZone": ZONA_HORARIA},
    }


def sincronizar(actividad):
    """Crea el evento (si la actividad aún no tiene) o lo actualiza.

    Devuelve None si Google Calendar no está configurado, True si se sincronizó
    y False si Google respondió con un error."""
    if not activo():
        return None
    try:
        eventos = _servicio().events()
        datos = _datos_evento(actividad)
        if actividad.google_evento_id:
            eventos.patch(calendarId=settings.GOOGLE_CALENDAR_ID, eventId=actividad.google_evento_id,
                          body=datos).execute()
        else:
            evento = eventos.insert(calendarId=settings.GOOGLE_CALENDAR_ID, body=datos).execute()
            actividad.google_evento_id = evento["id"]
            actividad.save(update_fields=["google_evento_id"])
        return True
    except Exception:
        logger.exception("No se pudo sincronizar la actividad %s con Google Calendar", actividad.pk)
        return False
