from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Recipe(models.Model):
    title = models.CharField("Название", max_length=100, unique=True)
    minutes = models.PositiveSmallIntegerField(
        "Время, мин",
        validators=[MinValueValidator(1), MaxValueValidator(1440)],
    )
    ingredients = models.TextField("Ингредиенты", max_length=2000)
    instructions = models.TextField("Приготовление", max_length=4000)
    notes = models.CharField("Заметка", max_length=100, blank=True)

    class Meta:
        ordering = ["-pk"]
