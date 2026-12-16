import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Cargar las variables del archivo .env. override=True: el .env manda aunque la terminal
# ya tenga esas variables (por ejemplo, las que carga «pipenv shell» al abrirse).
load_dotenv(BASE_DIR / ".env", override=True)

SECRET_KEY = os.getenv("SECRET_KEY")

DEBUG = os.getenv("DEBUG", "False") == "True"

ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "crispy_forms",
    "crispy_bootstrap5",
    "core",
    "contactos",
    "propiedades",
    "actividades",
    "documentos",
    "captacion",
    "comercial",
    "correo",
    "portal",
    "usuarios",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.empresa",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Formularios con crispy-forms (estilo Bootstrap 5) ---
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"

# --- Archivos estáticos y subidos ---
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"                  # fotos públicas de las propiedades
PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"  # documentos y fotos de solicitudes (solo CRM)

MAX_FOTO_MB = 5
MAX_DOCUMENTO_MB = 10

# --- Inicio de sesión ---
LOGIN_URL = "core:login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "core:login"


# --- Correo (Gmail). Sin usuario ni contraseña, los correos se muestran en la terminal ---
GMAIL_USUARIO = os.getenv("GMAIL_USUARIO", "")
EMAIL_HOST_PASSWORD = os.getenv("GMAIL_CONTRASENA_APLICACION", "").replace(" ", "")
if GMAIL_USUARIO and EMAIL_HOST_PASSWORD:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
EMAIL_HOST = "smtp.gmail.com"
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_USE_SSL = False
EMAIL_HOST_USER = GMAIL_USUARIO
DEFAULT_FROM_EMAIL = f"MMCONTAPROP SPA <{GMAIL_USUARIO}>" if GMAIL_USUARIO else "webmaster@localhost"
CORREO_RESPONDER_A = GMAIL_USUARIO
CORREO_LIMITE_DIARIO = 500
EMAIL_TIMEOUT = 10  # segundos: si Gmail no responde, el formulario del portal no queda esperando

# --- Datos de la empresa que se muestran en el portal ---
EMPRESA = {
    "nombre": "MMCONTAPROP SPA",
    "lema": "Servicios Contables - Corretaje de Propiedades",
    "telefono": os.getenv("EMPRESA_TELEFONO", ""),
    "email": os.getenv("EMPRESA_EMAIL", ""),
}
# Correo que recibe los avisos automáticos del portal. Si no se define, se usa el de la empresa.
CORREO_AVISOS = os.getenv("CORREO_AVISOS", "").strip() or EMPRESA["email"]
# Para el enlace de WhatsApp (wa.me) el número va solo con dígitos: «+56 9 1234 5678» -> «56912345678».
EMPRESA["whatsapp"] = "".join(c for c in EMPRESA["telefono"] if c.isdigit())
# Enlace que abre Gmail en la web con un correo nuevo dirigido a la empresa.
EMPRESA["gmail"] = f"https://mail.google.com/mail/?view=cm&fs=1&to={EMPRESA['email']}" if EMPRESA["email"] else ""

# --- Google Calendar. Sin ID o sin credenciales, las actividades no se sincronizan ---
GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "")
# Credenciales: el JSON de la cuenta de servicio, en una sola línea.
GOOGLE_CREDENCIALES_JSON = os.getenv("GOOGLE_CREDENCIALES_JSON", "")
