from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models


# Границы используются и в модели, и в форме, чтобы сервер и браузер проверяли одни и те же диапазоны.
MAX_PLAYERS = 100
MAX_MINUTES = 1440
# Регулярное выражение перечисляет символы, которые нельзя записывать в XML. inverse_match запрещает совпадение.
validate_text = RegexValidator(
    regex=r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]",
    inverse_match=True,
    message="Текст содержит недопустимые символы.",
)
# В коротких полях переносы строк запрещены. В описании они допустимы.
validate_short_text = RegexValidator(
    regex=r"[\n\r\u0085\u2028\u2029]",
    inverse_match=True,
    message="Запишите значение в одну строку.",
)


# Каждый объект BoardGame соответствует одной строке таблицы games_boardgame. Django сам добавляет ключ id.
class BoardGame(models.Model):
    # CharField хранит короткий текст с ограничением длины. Текст в кавычках используется как подпись поля.
    title = models.CharField(
        "Название", max_length=100, validators=[validate_text, validate_short_text],
    )
    publisher = models.CharField(
        "Издатель", max_length=100, validators=[validate_text, validate_short_text],
    )
    category = models.CharField(
        "Жанр", max_length=60, validators=[validate_text, validate_short_text],
    )
    # Числовые поля проверяются по допустимым границам. Общий диапазон игроков проверяется ниже в clean().
    min_players = models.PositiveSmallIntegerField(
        "От, игроков", validators=[MinValueValidator(1), MaxValueValidator(MAX_PLAYERS)],
    )
    max_players = models.PositiveSmallIntegerField(
        "До, игроков", validators=[MinValueValidator(1), MaxValueValidator(MAX_PLAYERS)],
    )
    minutes = models.PositiveSmallIntegerField(
        "Партия, мин", validators=[MinValueValidator(1), MaxValueValidator(MAX_MINUTES)],
    )
    # TextField хранит многострочное описание игры.
    description = models.TextField("Описание", max_length=2000, validators=[validate_text])

    # Настройки таблицы. Более новые ключи идут первыми, а название и издатель вместе должны быть уникальны.
    class Meta:
        ordering = ["-pk"]
        unique_together = [("title", "publisher")]
        verbose_name = "настольная игра"
        verbose_name_plural = "настольные игры"

    # Django вызывает этот метод при проверке формы. Два заполненных числа сравниваются между собой.
    def clean(self):
        if (
            self.min_players is not None
            and self.max_players is not None
            and self.min_players > self.max_players
        ):
            # Имя max_players связывает текст ошибки с конкретным полем формы.
            raise ValidationError({"max_players": "Максимум должен быть не меньше минимума."})

    # Так Django получает читаемое название объекта, например для админки.
    def __str__(self):
        return self.title
