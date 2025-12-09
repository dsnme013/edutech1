from pathlib import Path
# import os  # ← add this

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "django-insecure-change-me"
DEBUG = True
ALLOWED_HOSTS = ["*"] # "*" is fine for local testing
                      # But never use "*" in production — it means anyone can send requests with any Host header.

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "calendar_app",
    "core",
    "topics",
    "assignments",
    "teacher",
    
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "core.middleware.NoStoreForAuthMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "student_schedule.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',   # keep default
    # 'core.auth.AdmissionBackend',
    "core.backends.AdmissionNumberBackend",
]

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/after-login/"
# LOGIN_REDIRECT_URL = "/student/home/" 

# LOGOUT_REDIRECT_URL = "/login/"
LOGOUT_REDIRECT_URL = "/"
# LOGOUT_REDIRECT_URL = "public-home"


# # Django login settings
# LOGIN_URL = "login"
# LOGIN_REDIRECT_URL = "student-schedule"
# LOGOUT_REDIRECT_URL = "login"

WSGI_APPLICATION = "student_schedule.wsgi.application"

# -------- PostgreSQL --------
# DATABASES = {
#     "default": {
#         "ENGINE": "django.db.backends.postgresql",
#         "NAME": os.environ.get("POSTGRES_DB", "student_schedule"),
#         "USER": os.environ.get("POSTGRES_USER", "postgres"),
#         "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
#         "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
#         "PORT": os.environ.get("POSTGRES_PORT", "5432"),
#         # Keep connections open and reuse them for better perf:
#         "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
#         # SSL if your provider requires it; locally "prefer" is fine:
#         "OPTIONS": {"sslmode": os.environ.get("POSTGRES_SSLMODE", "prefer")},
#     }
# }

DATABASES = {
    "default": {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'schedule_full_2',      # Database name
        'USER': 'postgres',      # Database user
        'PASSWORD': '28031997@Sm',  # Database password
        'HOST': 'localhost',          # Database host
        'PORT': '5432',                   # PostgreSQL default port (5432 by default)
        'CONN_MAX_AGE': 60,     # keep for 60 seconds
        'OPTIONS': {
            'sslmode': 'prefer' # ssl mode directly
        }
    }
}

# ----------------------------

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True   # Postgres stores in UTC; Django converts using TIME_ZONE

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]

MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL  = "/media/"


DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
