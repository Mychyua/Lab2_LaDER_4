import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from django.conf import settings
from django.core.exceptions import ValidationError

from .forms import RecipeForm


RECIPE_FIELDS = RecipeForm.Meta.fields


class RecipeXMLBuilder(ET.TreeBuilder):
    def doctype(self, name, public_id, system_id):
        raise ValidationError("В XML нельзя использовать DOCTYPE.")


def xml_container(element):
    return (
        not element.attrib
        and not (element.text or "").strip()
        and all(not (child.tail or "").strip() for child in element)
    )


def xml_text(element):
    if element.attrib or len(element):
        raise ValidationError(f"Элемент <{element.tag}> должен содержать только текст.")
    return element.text or ""


def read_xml(text):
    try:
        parser = ET.XMLParser(target=RecipeXMLBuilder())
        root = ET.fromstring(text, parser=parser)
    except ET.ParseError as error:
        line, column = error.position
        raise ValidationError(f"Ошибка XML в строке {line}, столбце {column + 1}.") from error

    if root.tag != "recipes" or not xml_container(root):
        raise ValidationError("Ожидается корневой элемент <recipes>.")

    recipes = []
    for number, entry in enumerate(root, start=1):
        tags = [field.tag for field in entry]
        if (entry.tag != "recipe" or not xml_container(entry)
                or len(tags) != len(RECIPE_FIELDS) or set(tags) != set(RECIPE_FIELDS)):
            raise ValidationError(f"Рецепт №{number} содержит неверный набор полей XML.")

        recipe = {}
        for field in entry:
            if field.tag == "ingredients":
                if not xml_container(field) or any(item.tag != "ingredient" for item in field):
                    raise ValidationError(f"Рецепт №{number}: внутри <ingredients> нужны элементы <ingredient>.")
                recipe["ingredients"] = [xml_text(item) for item in field]
            else:
                recipe[field.tag] = xml_text(field)
        recipes.append(recipe)
    return recipes


def validate_recipe(recipe, number, file_format):
    if not isinstance(recipe, dict) or set(recipe) != set(RECIPE_FIELDS):
        raise ValidationError(f"Рецепт №{number} должен содержать {', '.join(RECIPE_FIELDS)}.")

    for field in ("title", "instructions"):
        if not isinstance(recipe[field], str):
            raise ValidationError(f"Рецепт №{number}: поле {field} должно содержать текст.")
    if file_format == "json" and type(recipe["minutes"]) is not int:
        raise ValidationError(f"Рецепт №{number}: поле minutes должно быть целым числом.")

    ingredients = recipe["ingredients"]
    if not isinstance(ingredients, list) or not ingredients or any(
        not isinstance(item, str) or len(item.strip().splitlines()) != 1 for item in ingredients
    ):
        raise ValidationError(f"Рецепт №{number}: укажите список непустых строк в ingredients.")

    form = RecipeForm({**recipe, "ingredients": "\n".join(ingredients)}, check_duplicates=False)
    if not form.is_valid():
        field, errors = next(iter(form.errors.items()))
        label = form.fields[field].label if field in form.fields else "Рецепт"
        raise ValidationError(f"Рецепт №{number}, поле «{label}»: {errors[0]}")
    return form.cleaned_data


def read_recipes(content, file_format):
    if len(content) > settings.MAX_RECIPE_FILE_SIZE:
        raise ValidationError("Размер файла превышает 1 МБ.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValidationError("Сохраните файл в кодировке UTF-8.") from error

    if file_format == "xml":
        recipes = read_xml(text)
    else:
        try:
            recipes = json.loads(text)
        except (ValueError, RecursionError) as error:
            raise ValidationError("Не удалось разобрать JSON.") from error
        if not isinstance(recipes, list):
            raise ValidationError("В JSON ожидается массив рецептов.")

    return [validate_recipe(recipe, number, file_format) for number, recipe in enumerate(recipes, 1)]


def write_recipes(recipes, file_format):
    # В форме и SQLite ингредиенты хранятся текстом, а в файлах — списком.
    records = [
        {**recipe, "ingredients": recipe["ingredients"].splitlines()}
        for recipe in recipes
    ]
    if file_format == "json":
        return (json.dumps(records, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    root = ET.Element("recipes")
    for recipe in records:
        entry = ET.SubElement(root, "recipe")
        for field in RECIPE_FIELDS:
            element = ET.SubElement(entry, field)
            if field == "ingredients":
                for item in recipe[field]:
                    ET.SubElement(element, "ingredient").text = item
            else:
                element.text = str(recipe[field])
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def save_file(content, file_format):
    directory = settings.RECIPE_FILES_DIR
    directory.mkdir(parents=True, exist_ok=True)
    temporary_file = NamedTemporaryFile(dir=directory, suffix=".tmp", delete=False)

    # Каталог увидит файл только после записи целиком и смены расширения.
    temporary_path = Path(temporary_file.name)
    try:
        with temporary_file:
            temporary_file.write(content)
        temporary_path.replace(temporary_path.with_suffix(f".{file_format}"))
    finally:
        temporary_path.unlink(missing_ok=True)


def load_catalog(file_format):
    recipes = []
    errors = []
    try:
        paths = sorted(settings.RECIPE_FILES_DIR.iterdir())
    except FileNotFoundError:
        return recipes, errors
    except OSError:
        return recipes, ["Не удалось прочитать папку uploads."]

    for path in paths:
        if path.suffix.lower() != f".{file_format}":
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            with path.open("rb") as file:
                content = file.read(settings.MAX_RECIPE_FILE_SIZE + 1)
            recipes.extend(read_recipes(content, file_format))
        except ValidationError as error:
            errors.append(f"{path.name}: {error.messages[0]}")
        except OSError:
            errors.append(f"{path.name}: не удалось прочитать файл.")
    return recipes, errors
