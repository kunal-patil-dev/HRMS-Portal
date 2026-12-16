import os
from datetime import time
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-key")
DEBUG = os.getenv("DEBUG", "True").lower() == "true"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "hrms",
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
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"

DB_ENGINE = os.getenv("DB_ENGINE", "sqlite").strip().lower()
if DB_ENGINE == "sqlite":
    sqlite_file = Path(os.getenv("SQLITE_FILE", "db.sqlite3")).expanduser()
    if not sqlite_file.is_absolute():
        sqlite_file = BASE_DIR / sqlite_file
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": sqlite_file}}
elif DB_ENGINE == "mysql":
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.getenv("DB_NAME", "hrms"),
        "USER": os.getenv("DB_USER", "root"),
        "PASSWORD": os.getenv("DB_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "PORT": os.getenv("DB_PORT", "3306"),
        "OPTIONS": {"charset": "utf8mb4"},
    }}
else:
    raise ValueError("DB_ENGINE must be either 'sqlite' or 'mysql'.")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend" if DEBUG else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "True").lower() == "true"
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "HRMS <no-reply@example.com>")


def _attendance_time(name, default):
    value = os.getenv(name, default)
    try:
        return time.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{name} must use 24-hour HH:MM format.") from exc


ATTENDANCE_SHIFT_START = _attendance_time("ATTENDANCE_SHIFT_START", "09:00")
ATTENDANCE_LATE_AFTER = _attendance_time("ATTENDANCE_LATE_AFTER", "09:10")
ATTENDANCE_SHIFT_END = _attendance_time("ATTENDANCE_SHIFT_END", "18:00")
ATTENDANCE_BREAK_TARGET_MINUTES = int(os.getenv("ATTENDANCE_BREAK_TARGET_MINUTES", "60"))
ATTENDANCE_DAILY_TARGET_MINUTES = int(os.getenv("ATTENDANCE_DAILY_TARGET_MINUTES", "480"))
if ATTENDANCE_SHIFT_END <= ATTENDANCE_SHIFT_START:
    raise ValueError("ATTENDANCE_SHIFT_END must be after ATTENDANCE_SHIFT_START.")
if not ATTENDANCE_SHIFT_START <= ATTENDANCE_LATE_AFTER < ATTENDANCE_SHIFT_END:
    raise ValueError("ATTENDANCE_LATE_AFTER must be within the attendance shift.")
if ATTENDANCE_BREAK_TARGET_MINUTES < 0 or ATTENDANCE_DAILY_TARGET_MINUTES <= 0:
    raise ValueError("ATTENDANCE_BREAK_TARGET_MINUTES must be nonnegative and daily target minutes positive.")

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"
