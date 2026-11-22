from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models


validate_text = RegexValidator(
    regex=r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]",
    inverse_match=True,
    message="Текст содержит недопустимые символы.",
)


class Recipe(models.Model):
    title = models.CharField("Название", max_length=100, validators=[validate_text])
    minutes = models.PositiveSmallIntegerField(
        "Время, мин", validators=[MinValueValidator(1), MaxValueValidator(1440)],
    )
    ingredients = models.TextField(
        "Ингредиенты", max_length=2000, validators=[validate_text],
    )
    instructions = models.TextField(
        "Приготовление", max_length=4000, validators=[validate_text],
    )

    class Meta:
        ordering = ["-pk"]
        unique_together = [("title", "minutes", "ingredients", "instructions")]
        verbose_name = "рецепт"
        verbose_name_plural = "рецепты"

    def __str__(self):
        return self.title
