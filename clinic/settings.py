import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("SECRET_KEY", "local-demo-only-change-before-sharing")
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
PATIENT_ONLY = os.getenv("PATIENT_ONLY") == "1"
PATIENT_URL = os.getenv("PATIENT_URL", "")
ROOT_URLCONF = "clinic.views"
INSTALLED_APPS = ["django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions", "channels", "clinic"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [ROOT / "templates"],
              "OPTIONS": {"context_processors": ["django.template.context_processors.request"]}}]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
    "NAME": os.getenv("QUEUE_DB", ROOT / "queue.sqlite3"),
    "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 15},
    "TEST": {"NAME": ROOT / "test-queue.sqlite3"}}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TIME_ZONE = "UTC"
REDIS_URL = os.getenv("REDIS_URL")
CHANNEL_LAYERS = {"default": {
    "BACKEND": "channels_redis.core.RedisChannelLayer",
    "CONFIG": {"hosts": [REDIS_URL], "prefix": "willowqueue"},
} if REDIS_URL else {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
