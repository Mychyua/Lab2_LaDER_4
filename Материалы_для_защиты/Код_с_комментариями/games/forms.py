from pathlib import Path

from django import forms
from django.conf import settings
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError

from .models import MAX_MINUTES, MAX_PLAYERS, BoardGame


# Ключи используются в URL и расширениях файлов. Значения отображаются на экране.
FILE_FORMATS = {"json": "JSON", "xml": "XML"}
SOURCES = {"db": "SQLite", **FILE_FORMATS}
DUPLICATE_MESSAGE = "Игра с таким названием и издателем уже есть в SQLite."


# ModelForm берёт текстовые поля и правила из модели. Числа объявлены явно, чтобы задать границы виджетам HTML.
class BoardGameForm(forms.ModelForm):
    min_players = forms.IntegerField(label="От, игроков", min_value=1, max_value=MAX_PLAYERS)
    max_players = forms.IntegerField(label="До, игроков", min_value=1, max_value=MAX_PLAYERS)
    minutes = forms.IntegerField(label="Партия, мин", min_value=1, max_value=MAX_MINUTES)

    # fields определяет состав и порядок формы. widgets настраивает, как выглядят отдельные поля.
    class Meta:
        model = BoardGame
        fields = ["title", "publisher", "category", "min_players", "max_players", "minutes", "description"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Например, Каркассон"}),
            "publisher": forms.TextInput(attrs={"placeholder": "Название издательства"}),
            "category": forms.TextInput(attrs={"placeholder": "Например, стратегия"}),
            "description": forms.Textarea(attrs={"rows": 4, "placeholder": "О чём игра и как проходит партия"}),
        }
        # Ошибка ограничения unique_together выводится над формой, поскольку относится к двум полям сразу.
        error_messages = {NON_FIELD_ERRORS: {"unique_together": DUPLICATE_MESSAGE}}

    # *args и **kwargs передают обычные параметры Django, например данные POST или существующую запись.
    def __init__(self, *args, check_duplicates=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.check_duplicates = check_duplicates
        # Добавляем класс Bootstrap, сохраняя уже заданные классы виджетов.
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

    # Этот метод возвращает описание с едиными переносами строк для базы и файлов.
    def clean_description(self):
        return self.cleaned_data["description"].replace("\r\n", "\n").replace("\r", "\n")

    # Файловому источнику проверка таблицы не нужна. Для SQLite вызывается штатная проверка Django.
    def validate_unique(self):
        if self.check_duplicates and self.cleaned_data.get("storage", "db") == "db":
            super().validate_unique()


# Форма добавления наследует поля игры и добавляет один список выбора места сохранения.
class AddGameForm(BoardGameForm):
    storage = forms.ChoiceField(
        label="Сохранить в",
        choices=list(SOURCES.items()),
        initial="db",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


# Обычная форма Django принимает файл через request.FILES. Она не связана с моделью игры.
class UploadForm(forms.Form):
    file = forms.FileField(
        label="Файл с играми",
        help_text="JSON или XML в кодировке UTF-8, до 1 МБ.",
        widget=forms.FileInput(attrs={"class": "form-control", "accept": ".json,.xml"}),
    )

    # Проверяем расширение и размер. Само содержимое проверит game_files.py.
    def clean_file(self):
        upload = self.cleaned_data["file"]
        if Path(upload.name).suffix.lower()[1:] not in FILE_FORMATS:
            raise ValidationError("Выберите файл с расширением .json или .xml.")
        if upload.size > settings.MAX_GAME_FILE_SIZE:
            raise ValidationError("Размер файла превышает 1 МБ.")
        return upload
