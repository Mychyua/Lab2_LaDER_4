import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured


# Путь к корню проекта, где лежит manage.py. От него считаются пути к базе и файлам.
BASE_DIR = Path(__file__).resolve().parent.parent

# На хостинге задаются реальный домен и отдельный секретный ключ.
# Если задан DJANGO_HOST, проект работает в режиме хостинга. Иначе разрешены локальные адреса.
HOST = os.environ.get("DJANGO_HOST", "").strip()
DEBUG = not HOST
ALLOWED_HOSTS = [HOST] if HOST else ["localhost", "127.0.0.1", "[::1]"]
# Секретный ключ Django подписывает служебные данные. На хостинге его задают через окружение.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if HOST and not SECRET_KEY:
    raise ImproperlyConfigured("Для опубликованного сайта задайте DJANGO_SECRET_KEY.")
if DEBUG and not SECRET_KEY:
    SECRET_KEY = "django-insecure-local-key-for-lab4-only"

# Здесь Django находит встроенные возможности и приложение games с моделью настольной игры.
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "games",
]

# Каждый запрос и ответ проходят эту цепочку. Например, здесь проверяется CSRF-токен формы.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Первый параметр указывает маршруты. Второй указывает объект, через который сервер вызывает Django.
ROOT_URLCONF = "game_catalog.urls"
WSGI_APPLICATION = "game_catalog.wsgi.application"

# APP_DIRS разрешает искать шаблоны внутри приложений. Контекстные процессоры добавляют, например, сообщения.
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {
        "context_processors": [
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ],
    },
}]

# SQLite хранится в одном локальном файле. Копия проекта использует свой путь BASE_DIR.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    },
}

# Эти правила Django применяет к паролям пользователей, включая администратора.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ru"
TIME_ZONE = "Asia/Yekaterinburg"
USE_TZ = True
# Если в модели нет своего первичного ключа, Django добавит целочисленный id этого типа.
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# STATIC_URL задаёт адрес статики, а collectstatic складывает её в STATIC_ROOT.
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# JSON и XML хранятся здесь. MAX_GAME_FILE_SIZE ограничивает один файл одним мебибайтом.
GAME_FILES_DIR = BASE_DIR / "game_uploads"
MAX_GAME_FILE_SIZE = 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 1

# В режиме хостинга запросы перенаправляются на HTTPS. Служебные cookie передаются по защищённому соединению.
if HOST:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
