import os

from django.core.wsgi import get_wsgi_application


# WSGI связывает веб-сервер с Django. Сначала задаём настройки, затем создаём объект application.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "game_catalog.settings")
application = get_wsgi_application()
