from django.contrib import admin

from .forms import RecipeForm
from .models import Recipe


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    form = RecipeForm
    list_display = ("title", "minutes")
