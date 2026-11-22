from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models


MAX_PLAYERS = 100
MAX_MINUTES = 1440
validate_text = RegexValidator(
    regex=r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]",
    inverse_match=True,
    message="Текст содержит недопустимые символы.",
)
validate_short_text = RegexValidator(
    regex=r"[\n\r\u0085\u2028\u2029]",
    inverse_match=True,
    message="Запишите значение в одну строку.",
)


class BoardGame(models.Model):
    title = models.CharField(
        "Название", max_length=100, validators=[validate_text, validate_short_text],
    )
    publisher = models.CharField(
        "Издатель", max_length=100, validators=[validate_text, validate_short_text],
    )
    category = models.CharField(
        "Жанр", max_length=60, validators=[validate_text, validate_short_text],
    )
    min_players = models.PositiveSmallIntegerField(
        "От, игроков", validators=[MinValueValidator(1), MaxValueValidator(MAX_PLAYERS)],
    )
    max_players = models.PositiveSmallIntegerField(
        "До, игроков", validators=[MinValueValidator(1), MaxValueValidator(MAX_PLAYERS)],
    )
    minutes = models.PositiveSmallIntegerField(
        "Партия, мин", validators=[MinValueValidator(1), MaxValueValidator(MAX_MINUTES)],
    )
    description = models.TextField("Описание", max_length=2000, validators=[validate_text])

    class Meta:
        ordering = ["-pk"]
        unique_together = [("title", "publisher")]
        verbose_name = "настольная игра"
        verbose_name_plural = "настольные игры"

    def clean(self):
        if (
            self.min_players is not None
            and self.max_players is not None
            and self.min_players > self.max_players
        ):
            raise ValidationError({"max_players": "Максимум должен быть не меньше минимума."})

    def __str__(self):
        return self.title
