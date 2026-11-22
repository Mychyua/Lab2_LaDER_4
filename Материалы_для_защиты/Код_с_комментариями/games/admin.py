from django.contrib import admin

from .forms import BoardGameForm
from .models import BoardGame


# Декоратор регистрирует BoardGame в стандартной админке Django.
@admin.register(BoardGame)
class BoardGameAdmin(admin.ModelAdmin):
    # Админка использует ту же форму проверки. list_display задаёт столбцы административного списка.
    form = BoardGameForm
    list_display = ("title", "publisher", "category", "minutes")
