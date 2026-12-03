from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4
from xml.etree import ElementTree as ET

from django.conf import settings
from django.core.exceptions import ValidationError

from .forms import RecipeForm


def read_xml(content):
    try:
        root = ET.fromstring(content.decode("utf-8-sig"))
    except UnicodeDecodeError as error:
        raise ValidationError("Сохраните файл в кодировке UTF-8.") from error
    except ET.ParseError as error:
        line, column = error.position
        raise ValidationError(f"Ошибка XML в строке {line}, столбце {column + 1}.") from error

    if root.tag != "recipes":
        raise ValidationError("Ожидается корневой тег <recipes>.")

    recipes = []
    for number, entry in enumerate(root, start=1):
        tags = sorted(field.tag for field in entry)
        if "notes" in tags:
            tags.remove("notes")
        if entry.tag != "recipe" or tags != ["ingredients", "instructions", "minutes", "title"]:
            raise ValidationError(
                f"Рецепт №{number} должен содержать title, minutes, ingredients и instructions."
            )
        ingredients = entry.find("ingredients")
        if any(item.tag != "ingredient" for item in ingredients):
            raise ValidationError(f"Рецепт №{number}. Ожидаются теги <ingredient>.")

        form = RecipeForm({
            "title": entry.findtext("title"),
            "minutes": entry.findtext("minutes"),
            "ingredients": "\n".join(item.text or "" for item in ingredients),
            "instructions": entry.findtext("instructions"),
            "notes": entry.findtext("notes", default=""),
        }, check_duplicates=False)
        if not form.is_valid():
            field, errors = next(iter(form.errors.items()))
            raise ValidationError(f"Рецепт №{number}, поле «{form.fields[field].label}». {errors[0]}")
        recipes.append(form.cleaned_data)
    return recipes


def write_xml(recipes):
    root = ET.Element("recipes")
    for recipe in recipes:
        entry = ET.SubElement(root, "recipe")
        ET.SubElement(entry, "title").text = recipe["title"]
        ET.SubElement(entry, "minutes").text = str(recipe["minutes"])
        ingredients = ET.SubElement(entry, "ingredients")
        for item in recipe["ingredients"].splitlines():
            ET.SubElement(ingredients, "ingredient").text = item
        ET.SubElement(entry, "instructions").text = recipe["instructions"]
        if recipe["notes"]:
            ET.SubElement(entry, "notes").text = recipe["notes"]
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def save_xml(content):
    recipes = read_xml(content)
    directory = settings.RECIPE_FILES_DIR
    directory.mkdir(parents=True, exist_ok=True)
    temporary = NamedTemporaryFile(dir=directory, suffix=".tmp", delete=False)
    temporary_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(content)
        temporary_path.replace(directory / f"{uuid4().hex}.xml")
    finally:
        temporary_path.unlink(missing_ok=True)
    return len(recipes)


def load_xml():
    recipes = []
    errors = []
    try:
        paths = sorted(settings.RECIPE_FILES_DIR.glob("*.xml"))
    except OSError:
        return recipes, ["Не удалось прочитать папку uploads."]

    for path in paths:
        try:
            recipes.extend(read_xml(path.read_bytes()))
        except ValidationError as error:
            errors.append(f"{path.name} — {error.messages[0]}")
        except OSError:
            errors.append(f"Не удалось прочитать {path.name}.")
    return recipes, errors
