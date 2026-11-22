import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from django.conf import settings
from django.core.exceptions import ValidationError

from .forms import BoardGameForm


# Один список полей используется в форме, при проверке импорта и при записи обоих форматов.
GAME_FIELDS = BoardGameForm.Meta.fields
NUMBER_FIELDS = {"min_players", "max_players", "minutes"}


# Парсер вызывает doctype, если встретит объявление типа документа. Для формата игр оно запрещено.
class GameXMLBuilder(ET.TreeBuilder):
    def doctype(self, name, public_id, system_id):
        raise ValidationError("В XML нельзя использовать DOCTYPE.")


# Контейнер может содержать дочерние теги и пробелы между ними. Атрибуты и произвольный текст не подходят.
def xml_container(element):
    return (
        not element.attrib
        and not (element.text or "").strip()
        and all(not (child.tail or "").strip() for child in element)
    )


# Сначала разбираем текст в дерево тегов. При ошибке синтаксиса сообщаем номер строки и столбца.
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
    # Каждый game должен содержать все поля ровно по одному разу. Номер нужен для сообщения об ошибке.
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
        # Преобразуем дочерние теги в словарь, который дальше проверит та же форма, что и ввод на сайте.
        games.append({field.tag: field.text or "" for field in entry})
    return games


# Сначала проверяем состав словаря. В JSON целые числа и строки должны иметь ровно нужные типы.
def validate_game(game, number, file_format):
    if not isinstance(game, dict) or set(game) != set(GAME_FIELDS):
        raise ValidationError(f"Игра №{number} должна содержать {', '.join(GAME_FIELDS)}.")

    if file_format == "json":
        for field in GAME_FIELDS:
            value = game[field]
            # Точная проверка типа отклоняет true и false, хотя в Python логические значения связаны с числами.
            if field in NUMBER_FIELDS and type(value) is not int:
                raise ValidationError(f"Игра №{number}: поле {field} должно быть целым числом.")
            if field not in NUMBER_FIELDS and not isinstance(value, str):
                raise ValidationError(f"Игра №{number}: поле {field} должно содержать текст.")

    # Форма проверяет диапазоны и длины. Файловый источник не обращается к базе за дубликатами.
    form = BoardGameForm(game, check_duplicates=False)
    if not form.is_valid():
        field, errors = next(iter(form.errors.items()))
        label = form.fields[field].label if field in form.fields else "Игра"
        raise ValidationError(f"Игра №{number}, поле «{label}»: {errors[0]}")
    return form.cleaned_data


# Общий вход для XML и JSON. Декодирование utf-8-sig принимает UTF-8 с меткой BOM и без неё.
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

    # Новая загрузка считается корректной, только если проверены все игры.
    return [validate_game(game, number, file_format) for number, game in enumerate(games, 1)]


# Возвращаем байты UTF-8. JSON формируется массивом, XML — деревом с корнем games.
def write_games(games, file_format):
    if file_format == "json":
        # ensure_ascii=False сохраняет кириллицу читаемой прямо в файле.
        return (json.dumps(list(games), ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    root = ET.Element("games")
    for game in games:
        entry = ET.SubElement(root, "game")
        for field in GAME_FIELDS:
            ET.SubElement(entry, field).text = str(game[field])
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


# Папка создаётся при первой записи. NamedTemporaryFile сам выбирает имя внутри неё.
def save_file(content, file_format):
    directory = settings.GAME_FILES_DIR
    directory.mkdir(parents=True, exist_ok=True)
    temporary_file = NamedTemporaryFile(dir=directory, suffix=".tmp", delete=False)

    # Каталог увидит файл только после записи целиком и смены расширения.
    temporary_path = Path(temporary_file.name)
    try:
        with temporary_file:
            temporary_file.write(content)
        # Расширение JSON или XML появляется после записи целиком. До этого каталог временный файл пропускает.
        temporary_path.replace(temporary_path.with_suffix(f".{file_format}"))
    finally:
        temporary_path.unlink(missing_ok=True)


# Возвращаем пару списков. Первый содержит игры, второй — сообщения о файлах, которые не удалось прочитать.
def load_catalog(file_format):
    games = []
    errors = []
    try:
        paths = sorted(settings.GAME_FILES_DIR.iterdir())
    except FileNotFoundError:
        return games, errors
    except OSError:
        return games, ["Не удалось прочитать папку game_uploads."]

    # Берём только файлы активного формата. Проблема с одним файлом не скрывает остальные игры.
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
