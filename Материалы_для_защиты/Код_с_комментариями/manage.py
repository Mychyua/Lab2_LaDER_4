import os
import sys

from django.core.management import execute_from_command_line


# Блок выполняется, когда запускают файл командой python manage.py.
if __name__ == "__main__":
    # Django узнаёт, из какого модуля загрузить настройки.
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "game_catalog.settings")
    # sys.argv содержит команду и её параметры, например runserver или migrate.
    execute_from_command_line(sys.argv)
