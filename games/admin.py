from django.contrib import admin

from .forms import BoardGameForm
from .models import BoardGame


@admin.register(BoardGame)
class BoardGameAdmin(admin.ModelAdmin):
    form = BoardGameForm
    list_display = ("title", "publisher", "category", "minutes")
