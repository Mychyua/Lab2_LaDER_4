from pathlib import Path

from django import forms
from django.conf import settings
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError

from .models import Recipe


FILE_FORMATS = {"json": "JSON", "xml": "XML"}
SOURCES = {"db": "SQLite", **FILE_FORMATS}
DUPLICATE_MESSAGE = "Такой рецепт уже есть в SQLite."


class RecipeForm(forms.ModelForm):
    minutes = forms.IntegerField(
        label="Время, мин", min_value=1, max_value=1440,
        widget=forms.NumberInput(attrs={"placeholder": "25"}),
    )

    class Meta:
        model = Recipe
        fields = ["title", "minutes", "ingredients", "instructions"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Например, сырники"}),
            "ingredients": forms.Textarea(attrs={"rows": 3, "placeholder": "Творог — 400 г"}),
            "instructions": forms.Textarea(attrs={"rows": 3, "placeholder": "Опишите шаги приготовления"}),
        }
        help_texts = {"ingredients": "По одному ингредиенту на строку."}
        error_messages = {NON_FIELD_ERRORS: {"unique_together": DUPLICATE_MESSAGE}}

    def __init__(self, *args, check_duplicates=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.check_duplicates = check_duplicates
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

    def clean_title(self):
        title = self.cleaned_data["title"]
        if len(title.splitlines()) != 1:
            raise ValidationError("Запишите название в одну строку.")
        return title

    def clean_ingredients(self):
        lines = self.cleaned_data["ingredients"].splitlines()
        return "\n".join(line.strip() for line in lines if line.strip())

    def clean_instructions(self):
        return self.cleaned_data["instructions"].replace("\r\n", "\n").replace("\r", "\n")

    def validate_unique(self):
        # Для файлов проверка уникальности в SQLite не нужна.
        if self.check_duplicates and self.cleaned_data.get("storage", "db") == "db":
            super().validate_unique()


class AddRecipeForm(RecipeForm):
    storage = forms.ChoiceField(
        label="Сохранить в",
        choices=list(SOURCES.items()),
        initial="db",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class UploadForm(forms.Form):
    file = forms.FileField(
        label="Файл с рецептами",
        help_text="JSON или XML в кодировке UTF-8, до 1 МБ.",
        widget=forms.FileInput(attrs={"class": "form-control", "accept": ".json,.xml"}),
    )

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if Path(upload.name).suffix.lower()[1:] not in FILE_FORMATS:
            raise ValidationError("Выберите файл с расширением .json или .xml.")
        if upload.size > settings.MAX_RECIPE_FILE_SIZE:
            raise ValidationError("Размер файла превышает 1 МБ.")
        return upload
