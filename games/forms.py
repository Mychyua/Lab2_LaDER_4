from pathlib import Path

from django import forms
from django.conf import settings
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError

from .models import MAX_MINUTES, MAX_PLAYERS, BoardGame


FILE_FORMATS = {"json": "JSON", "xml": "XML"}
SOURCES = {"db": "SQLite", **FILE_FORMATS}
DUPLICATE_MESSAGE = "Игра с таким названием и издателем уже есть в SQLite."


class BoardGameForm(forms.ModelForm):
    min_players = forms.IntegerField(label="От, игроков", min_value=1, max_value=MAX_PLAYERS)
    max_players = forms.IntegerField(label="До, игроков", min_value=1, max_value=MAX_PLAYERS)
    minutes = forms.IntegerField(label="Партия, мин", min_value=1, max_value=MAX_MINUTES)

    class Meta:
        model = BoardGame
        fields = ["title", "publisher", "category", "min_players", "max_players", "minutes", "description"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Например, Каркассон"}),
            "publisher": forms.TextInput(attrs={"placeholder": "Название издательства"}),
            "category": forms.TextInput(attrs={"placeholder": "Например, стратегия"}),
            "description": forms.Textarea(attrs={"rows": 4, "placeholder": "О чём игра и как проходит партия"}),
        }
        error_messages = {NON_FIELD_ERRORS: {"unique_together": DUPLICATE_MESSAGE}}

    def __init__(self, *args, check_duplicates=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.check_duplicates = check_duplicates
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

    def clean_description(self):
        return self.cleaned_data["description"].replace("\r\n", "\n").replace("\r", "\n")

    def validate_unique(self):
        if self.check_duplicates and self.cleaned_data.get("storage", "db") == "db":
            super().validate_unique()


class AddGameForm(BoardGameForm):
    storage = forms.ChoiceField(
        label="Сохранить в",
        choices=list(SOURCES.items()),
        initial="db",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class UploadForm(forms.Form):
    file = forms.FileField(
        label="Файл с играми",
        help_text="JSON или XML в кодировке UTF-8, до 1 МБ.",
        widget=forms.FileInput(attrs={"class": "form-control", "accept": ".json,.xml"}),
    )

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if Path(upload.name).suffix.lower()[1:] not in FILE_FORMATS:
            raise ValidationError("Выберите файл с расширением .json или .xml.")
        if upload.size > settings.MAX_GAME_FILE_SIZE:
            raise ValidationError("Размер файла превышает 1 МБ.")
        return upload
