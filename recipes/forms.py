from pathlib import Path

from django import forms
from django.conf import settings

from .models import Recipe


DUPLICATE_MESSAGE = "Рецепт с таким названием уже есть в SQLite."
SOURCES = {"db": "SQLite", "xml": "XML"}


class RecipeForm(forms.ModelForm):
    class Meta:
        model = Recipe
        fields = ["title", "minutes", "ingredients", "instructions", "notes"]
        widgets = {
            "ingredients": forms.Textarea(attrs={"rows": 3}),
            "instructions": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts = {"ingredients": "По одному ингредиенту на строку."}
        error_messages = {"title": {"unique": DUPLICATE_MESSAGE}}

    def __init__(self, *args, check_duplicates=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.check_duplicates = check_duplicates
        for field in self.fields.values():
            field.widget.attrs["class"] = (
                "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            )

    def clean_ingredients(self):
        lines = self.cleaned_data["ingredients"].splitlines()
        return "\n".join(line.strip() for line in lines if line.strip())

    def validate_unique(self):
        if self.check_duplicates and self.cleaned_data.get("storage", "db") == "db":
            super().validate_unique()


class AddRecipeForm(RecipeForm):
    storage = forms.ChoiceField(label="Сохранить в", choices=list(SOURCES.items()))


class UploadForm(forms.Form):
    file = forms.FileField(
        label="XML-файл",
        help_text="UTF-8, до 1 МБ.",
        widget=forms.FileInput(attrs={"class": "form-control", "accept": ".xml"}),
    )

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if Path(upload.name).suffix.lower() != ".xml":
            raise forms.ValidationError("Выберите файл с расширением .xml.")
        if upload.size > settings.MAX_RECIPE_FILE_SIZE:
            raise forms.ValidationError("Размер файла превышает 1 МБ.")
        return upload
