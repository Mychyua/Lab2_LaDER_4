import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from django.conf import settings
from django.core.exceptions import ValidationError

from .forms import BoardGameForm


GAME_FIELDS = BoardGameForm.Meta.fields
NUMBER_FIELDS = {"min_players", "max_players", "minutes"}


class GameXMLBuilder(ET.TreeBuilder):
    def doctype(self, name, public_id, system_id):
        raise ValidationError("В XML нельзя использовать DOCTYPE.")


def xml_container(element):
    return (
        not element.attrib
        and not (element.text or "").strip()
        and all(not (child.tail or "").strip() for child in element)
    )


def read_xml(text):
    try:
        parser = ET.XMLParser(target=GameXMLBuilder())
        root = ET.fromstring(text, parser=parser)
    except ET.ParseError as error:
        line, column = error.position
        raise ValidationError(f"Ошибка XML в строке {line}, столбце {column + 1}.") from error

    if root.tag != "games" or not xml_container(root):
        raise ValidationError("Ожидается корневой элемент <games>.")

    games = []
    for number, entry in enumerate(root, start=1):
        tags = [field.tag for field in entry]
        if (
            entry.tag != "game"
            or not xml_container(entry)
            or len(tags) != len(GAME_FIELDS)
            or set(tags) != set(GAME_FIELDS)
            or any(field.attrib or len(field) for field in entry)
        ):
            raise ValidationError(f"Игра №{number} содержит неверный набор полей XML.")
        games.append({field.tag: field.text or "" for field in entry})
    return games


def validate_game(game, number, file_format):
    if not isinstance(game, dict) or set(game) != set(GAME_FIELDS):
        raise ValidationError(f"Игра №{number} должна содержать {', '.join(GAME_FIELDS)}.")

    if file_format == "json":
        for field in GAME_FIELDS:
            value = game[field]
            if field in NUMBER_FIELDS and type(value) is not int:
                raise ValidationError(f"Игра №{number}: поле {field} должно быть целым числом.")
            if field not in NUMBER_FIELDS and not isinstance(value, str):
                raise ValidationError(f"Игра №{number}: поле {field} должно содержать текст.")

    form = BoardGameForm(game, check_duplicates=False)
    if not form.is_valid():
        field, errors = next(iter(form.errors.items()))
        label = form.fields[field].label if field in form.fields else "Игра"
        raise ValidationError(f"Игра №{number}, поле «{label}»: {errors[0]}")
    return form.cleaned_data


def read_games(content, file_format):
    if len(content) > settings.MAX_GAME_FILE_SIZE:
        raise ValidationError("Размер файла превышает 1 МБ.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValidationError("Сохраните файл в кодировке UTF-8.") from error

    if file_format == "xml":
        games = read_xml(text)
    else:
        try:
            games = json.loads(text)
        except (ValueError, RecursionError) as error:
            raise ValidationError("Не удалось разобрать JSON.") from error
        if not isinstance(games, list):
            raise ValidationError("В JSON ожидается массив игр.")

    return [validate_game(game, number, file_format) for number, game in enumerate(games, 1)]


def write_games(games, file_format):
    if file_format == "json":
        return (json.dumps(list(games), ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    root = ET.Element("games")
    for game in games:
        entry = ET.SubElement(root, "game")
        for field in GAME_FIELDS:
            ET.SubElement(entry, field).text = str(game[field])
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def save_file(content, file_format):
    directory = settings.GAME_FILES_DIR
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
    games = []
    errors = []
    try:
        paths = sorted(settings.GAME_FILES_DIR.iterdir())
    except FileNotFoundError:
        return games, errors
    except OSError:
        return games, ["Не удалось прочитать папку game_uploads."]

    for path in paths:
        if path.suffix.lower() != f".{file_format}":
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            with path.open("rb") as file:
                content = file.read(settings.MAX_GAME_FILE_SIZE + 1)
            games.extend(read_games(content, file_format))
        except ValidationError as error:
            errors.append(f"{path.name}: {error.messages[0]}")
        except OSError:
            errors.append(f"{path.name}: не удалось прочитать файл.")
    return games, errors
