import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from .models import BoardGame


# Базовая игра для проверок. В отдельных тестах меняются только поля, которые нужны для сценария.
GAME = {
    "title": "Остров маяков",
    "publisher": "Северный стол",
    "category": "Стратегия",
    "min_players": 2,
    "max_players": 4,
    "minutes": 45,
    "description": "Прокладывайте маршруты и стройте маяки.",
}
CATALOG = reverse("games:catalog")
ADD = reverse("games:add")
IMPORT = reverse("games:import")
SEARCH = reverse("games:search")


# TestCase поднимает отдельную SQLite и очищает изменения между тестами.
class BoardGameTests(TestCase):
    # Перед каждым тестом создаём временную папку вместо обычной папки загрузок.
    def setUp(self):
        uploads = TemporaryDirectory()
        self.addCleanup(uploads.cleanup)
        self.directory = Path(uploads.name)
        self.enterContext(self.settings(GAME_FILES_DIR=self.directory))

    # Вызываем реальную форму через тестовый POST. follow=True проверяет страницу после перенаправления.
    def add_game(self, storage="db", **changes):
        data = {**GAME, "storage": storage, **changes}
        return self.client.post(ADD, data, follow=True)

    # SimpleUploadedFile имитирует файл, выбранный в браузере.
    def upload(self, name, content):
        return self.client.post(IMPORT, {"file": SimpleUploadedFile(name, content)}, follow=True)

    def test_catalog_links_to_separate_add_form(self):
        response = self.client.get(CATALOG, {"source": "json"})
        self.assertContains(response, ADD + "?source=json")
        self.assertNotContains(response, 'name="title"')
        response = self.client.get(ADD, {"source": "json"})
        self.assertEqual(response.context["form"]["storage"].value(), "json")

    def test_saves_to_sqlite_and_displays_card(self):
        response = self.add_game()
        self.assertEqual(BoardGame.objects.get().title, GAME["title"])
        self.assertContains(response, "Игра сохранена в SQLite")
        self.assertContains(response, GAME["title"])
        self.assertContains(response, "2–4")
        self.assertEqual(list(self.directory.iterdir()), [])

    # Проверяем сообщение формы и ограничение SQLite при прямой попытке создать дубль через ORM.
    def test_sqlite_duplicate_depends_on_title_and_publisher(self):
        self.add_game()
        response = self.add_game(title="  Остров маяков  ", minutes=75, category="Семейная")
        self.assertContains(response, "Игра с таким названием и издателем уже есть в SQLite.")
        self.assertEqual(BoardGame.objects.count(), 1)
        self.add_game(publisher="Другой издатель")
        self.assertEqual(BoardGame.objects.count(), 2)

        with self.assertRaises(IntegrityError), transaction.atomic():
            BoardGame.objects.create(**GAME)

    def test_files_are_independent_of_sqlite_and_each_other(self):
        self.add_game()
        for source in ("json", "xml"):
            with self.subTest(source=source):
                response = self.add_game(source, title=f"{source} вариант")
                self.assertContains(response, f"{source} вариант")
                self.assertNotContains(response, 'id="game-search"')
                self.assertNotContains(response, "Изменить игру")
                self.assertEqual(len(list(self.directory.glob(f"*.{source}"))), 1)
        self.assertEqual(BoardGame.objects.count(), 1)
        self.assertNotContains(self.client.get(CATALOG, {"source": "xml"}), "json вариант")

    def test_file_can_contain_same_game_as_sqlite(self):
        self.add_game()
        self.assertContains(self.add_game("json"), "Игра сохранена в JSON.")
        self.assertEqual(BoardGame.objects.count(), 1)

    # Проверяем три разных ошибки формы и убеждаемся, что игра не была записана.
    def test_checks_field_limits_and_player_range(self):
        response = self.add_game(title="Две\nстроки", minutes=1441, min_players=5, max_players=2)
        self.assertContains(response, 'min="1" max="1440"')
        form = response.context["form"]
        self.assertSetEqual(set(form.errors), {"title", "minutes", "max_players"})
        self.assertFormError(form, "max_players", "Максимум должен быть не меньше минимума.")
        self.assertFalse(BoardGame.objects.exists())

    # Проверяем кириллицу в каждом текстовом поле, фрагмент AJAX и обычный GET каталога.
    def test_searches_all_text_fields_case_insensitively(self):
        BoardGame.objects.create(**GAME)
        BoardGame.objects.create(
            **{**GAME, "title": "Викторина", "publisher": "Другой", "category": "Семейная",
               "description": "Отвечайте на вопросы."}
        )
        for query in ("МАЯКОВ", "сЕвЕрНыЙ", "СТРАТЕГИЯ", "ПРОКЛАДЫВАЙТЕ"):
            with self.subTest(query=query):
                response = self.client.get(SEARCH, {"q": query})
                self.assertContains(response, GAME["title"])
                self.assertNotContains(response, "Викторина")
                self.assertNotContains(response, "<html")
        self.assertContains(self.client.get(SEARCH, {"q": ".*"}), "ничего не найдено")
        response = self.client.get(CATALOG, {"q": "ВИКТОРИНА"})
        self.assertContains(response, "Викторина")
        self.assertNotContains(response, GAME["title"])

    def test_search_html_escapes_game_text(self):
        BoardGame.objects.create(**{**GAME, "title": "<script>пример</script>"})
        response = self.client.get(SEARCH, {"q": "пример"})
        self.assertContains(response, "&lt;script&gt;пример&lt;/script&gt;")
        self.assertNotContains(response, "<script>")

    # Проверяем загрузку существующего объекта, отказ при неверном значении и сохранение правки.
    def test_edit_existing_game_and_reject_invalid_values(self):
        record = BoardGame.objects.create(**GAME)
        url = reverse("games:edit", args=[record.pk])
        self.assertContains(self.client.get(url), GAME["title"])
        response = self.client.post(url, {**GAME, "minutes": 0})
        self.assertIn("minutes", response.context["form"].errors)
        record.refresh_from_db()
        self.assertEqual(record.minutes, GAME["minutes"])

        response = self.client.post(url, {**GAME, "minutes": 35}, follow=True)
        self.assertContains(response, "Изменения сохранены.")
        record.refresh_from_db()
        self.assertEqual(record.minutes, 35)

    def test_edit_allows_unchanged_game_and_rejects_another_game(self):
        record = BoardGame.objects.create(**GAME)
        other = BoardGame.objects.create(**{**GAME, "title": "Другая игра"})
        url = reverse("games:edit", args=[record.pk])
        self.assertRedirects(self.client.post(url, GAME), CATALOG + "?source=db")
        response = self.client.post(url, {**GAME, "title": other.title})
        self.assertContains(response, "Игра с таким названием и издателем уже есть в SQLite.")
        record.refresh_from_db()
        self.assertEqual(record.title, GAME["title"])

    # GET должен показать подтверждение. POST без CSRF отклоняется.
    def test_delete_needs_post_and_csrf(self):
        record = BoardGame.objects.create(**GAME)
        url = reverse("games:delete", args=[record.pk])
        self.assertContains(self.client.get(url), "Удалить игру")
        self.assertTrue(BoardGame.objects.filter(pk=record.pk).exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(url).status_code, 403)
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Игра удалена.")
        self.assertFalse(BoardGame.objects.filter(pk=record.pk).exists())
        self.assertEqual(self.client.get(url).status_code, 404)

    # Скачанный файл должен импортироваться обратно и содержать те же данные.
    def test_export_and_reimport_in_both_formats(self):
        BoardGame.objects.create(**GAME)
        for file_format in ("json", "xml"):
            with self.subTest(file_format=file_format):
                export = reverse("games:export", args=[file_format])
                response = self.client.get(export, {"source": "db"})
                self.assertEqual(response["Content-Type"], f"application/{file_format}; charset=utf-8")
                self.assertIn(f'games.{file_format}', response["Content-Disposition"])
                imported = self.upload(f"../../проверка.{file_format.upper()}", response.content)
                self.assertContains(imported, "Файл загружен")
                self.assertContains(imported, GAME["title"])
                path, = self.directory.glob(f"*.{file_format}")
                self.assertNotIn("проверка", path.name)
                self.assertEqual(self.client.get(export, {"source": file_format}).content, response.content)
        self.assertEqual(BoardGame.objects.count(), 1)
        as_json = self.client.get(reverse("games:export", args=["json"]), {"source": "xml"})
        self.assertEqual(json.loads(as_json.content), [GAME])

    def test_examples_can_be_imported(self):
        directory = Path(__file__).parent / "static/games/examples"
        for file_format, title in (("json", "Остров маяков"), ("xml", "Следы в тумане")):
            with self.subTest(file_format=file_format):
                path = directory / f"games.{file_format}"
                self.assertContains(self.upload(path.name, path.read_bytes()), title)

    # Даже если первая запись валидна, ошибка во второй не должна оставлять файл в каталоге.
    def test_rejects_invalid_uploads_whole_batch(self):
        invalid_batch = json.dumps([GAME, {**GAME, "minutes": True}]).encode()
        bad_files = [
            ("bad.json", invalid_batch, "Игра №2"),
            ("bad.json", b"[]\xff", "кодировке UTF-8"),
            ("bad.txt", b"[]", "Выберите файл с расширением"),
            ("bad.xml", b"<games><broken></games>", "Ошибка XML"),
            ("bad.xml", b'<!DOCTYPE games [<!ENTITY e "blocked">]><games/>', "DOCTYPE"),
            ("big.json", b" " * (settings.MAX_GAME_FILE_SIZE + 1), "Размер файла превышает"),
        ]
        for name, content, message in bad_files:
            with self.subTest(name=name, message=message):
                self.assertContains(self.upload(name, content), message)
                self.assertEqual(list(self.directory.iterdir()), [])

    def test_catalog_reports_corrupt_file_and_keeps_valid_records(self):
        self.add_game("json")
        (self.directory / "broken.json").write_bytes(b"{")
        response = self.client.get(CATALOG, {"source": "json"})
        self.assertContains(response, "broken.json")
        self.assertContains(response, GAME["title"])
        export = reverse("games:export", args=["xml"])
        self.assertContains(
            self.client.get(export, {"source": "json"}, follow=True),
            "Экспорт невозможен",
        )
