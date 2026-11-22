import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from .models import Recipe


RECIPE = {
    "title": "Сырники",
    "minutes": 25,
    "ingredients": "Творог — 400 г\nМука — 100 г",
    "instructions": "Обжарьте с двух сторон.",
}
CATALOG = reverse("recipes:catalog")
IMPORT = reverse("recipes:import")
SEARCH = reverse("recipes:search")


class RecipeTests(TestCase):
    def setUp(self):
        uploads = TemporaryDirectory()
        self.addCleanup(uploads.cleanup)
        self.directory = Path(uploads.name)
        self.enterContext(self.settings(RECIPE_FILES_DIR=self.directory))

    def add_recipe(self, storage="db", **changes):
        data = {**RECIPE, "storage": storage, **changes}
        return self.client.post(CATALOG, data, follow=True)

    def upload(self, name, content):
        return self.client.post(IMPORT, {"file": SimpleUploadedFile(name, content)}, follow=True)

    def test_saves_to_sqlite_and_displays_message(self):
        response = self.add_recipe()
        self.assertEqual(Recipe.objects.get().title, RECIPE["title"])
        self.assertContains(response, "Рецепт сохранён в SQLite")
        self.assertContains(response, "Сырники")
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_sqlite_duplicate_and_database_constraint(self):
        self.add_recipe()
        response = self.add_recipe(ingredients="  Творог — 400 г\r\n\r\nМука — 100 г ")
        self.assertContains(response, "Такой рецепт уже есть в SQLite.")
        self.assertEqual(Recipe.objects.count(), 1)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Recipe.objects.create(**RECIPE)

    def test_files_are_independent_of_sqlite_and_each_other(self):
        self.add_recipe()
        for source in ("json", "xml"):
            with self.subTest(source=source):
                response = self.add_recipe(source)
                self.assertContains(response, RECIPE["title"])
                self.assertTemplateNotUsed(response, "recipes/edit.html")
                self.assertNotContains(response, "Поиск в SQLite")
                self.assertNotContains(response, "Изменить рецепт")
                self.assertEqual(len(list(self.directory.glob(f"*.{source}"))), 1)
        self.assertEqual(Recipe.objects.count(), 1)
        self.assertNotContains(self.client.get(CATALOG, {"source": "xml"}), "Рецептов: 2")

    def test_rejects_wrong_values(self):
        response = self.add_recipe(title="Название\nв две строки", minutes=1441, ingredients="  ")
        self.assertContains(response, 'min="1" max="1440"')
        form = response.context["form"]
        self.assertSetEqual(set(form.errors), {"title", "minutes", "ingredients"})
        self.assertFalse(Recipe.objects.exists())

    def test_searches_three_text_fields_case_insensitively(self):
        Recipe.objects.create(**RECIPE)
        Recipe.objects.create(**{**RECIPE, "title": "Компот", "ingredients": "Яблоки", "instructions": "Сварите"})
        for query in ("СЫРНИКИ", "тВоРоГ", "ОБЖАРЬТЕ"):
            with self.subTest(query=query):
                response = self.client.get(SEARCH, {"q": query})
                self.assertContains(response, "Сырники")
                self.assertNotContains(response, "Компот")
                self.assertNotContains(response, "<html")
        self.assertContains(self.client.get(SEARCH, {"q": ".*"}), "ничего не найдено")
        self.assertContains(self.client.get(CATALOG, {"q": "КОМПОТ"}), "Компот")
        self.assertNotContains(self.client.get(CATALOG, {"q": "КОМПОТ"}), "Удалить рецепт «Сырники»")

    def test_search_html_escapes_recipe_text(self):
        Recipe.objects.create(**{**RECIPE, "title": "<script>пример</script>"})
        response = self.client.get(SEARCH, {"q": "пример"})
        self.assertContains(response, "&lt;script&gt;пример&lt;/script&gt;")
        self.assertNotContains(response, "<script>")

    def test_edit_existing_recipe_and_reject_invalid_values(self):
        record = Recipe.objects.create(**RECIPE)
        url = reverse("recipes:edit", args=[record.pk])
        self.assertContains(self.client.get(url), "Сырники")
        self.assertContains(self.client.post(url, {**RECIPE, "minutes": 0}), "Сохранить изменения")
        record.refresh_from_db()
        self.assertEqual(record.minutes, 25)

        response = self.client.post(url, {**RECIPE, "minutes": 35}, follow=True)
        self.assertContains(response, "Изменения сохранены.")
        record.refresh_from_db()
        self.assertEqual(record.minutes, 35)

    def test_edit_allows_unchanged_recipe_but_rejects_another_recipe(self):
        record = Recipe.objects.create(**RECIPE)
        other = Recipe.objects.create(**{**RECIPE, "title": "Другой рецепт"})
        url = reverse("recipes:edit", args=[record.pk])
        self.assertRedirects(self.client.post(url, RECIPE), CATALOG + "?source=db#recipes")
        response = self.client.post(url, {**RECIPE, "title": other.title})
        self.assertContains(response, "Такой рецепт уже есть в SQLite.")
        record.refresh_from_db()
        self.assertEqual(record.title, RECIPE["title"])

    def test_delete_needs_post_and_csrf(self):
        record = Recipe.objects.create(**RECIPE)
        url = reverse("recipes:delete", args=[record.pk])
        self.assertContains(self.client.get(url), "Удалить рецепт")
        self.assertTrue(Recipe.objects.filter(pk=record.pk).exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(url).status_code, 403)
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Рецепт удалён.")
        self.assertFalse(Recipe.objects.filter(pk=record.pk).exists())
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_export_and_reimport_in_both_formats(self):
        Recipe.objects.create(**RECIPE)
        for file_format in ("json", "xml"):
            with self.subTest(file_format=file_format):
                export = reverse("recipes:export", args=[file_format])
                response = self.client.get(export, {"source": "db"})
                self.assertEqual(response["Content-Type"], f"application/{file_format}; charset=utf-8")
                self.assertIn(f'recipes.{file_format}', response["Content-Disposition"])
                imported = self.upload(f"../../проверка.{file_format.upper()}", response.content)
                self.assertContains(imported, "Файл загружен")
                self.assertContains(imported, RECIPE["title"])
                path, = self.directory.glob(f"*.{file_format}")
                self.assertNotIn("проверка", path.name)
                self.assertEqual(self.client.get(export, {"source": file_format}).content, response.content)
        self.assertEqual(Recipe.objects.count(), 1)

    def test_reads_example_xml_from_lab3(self):
        path = Path(__file__).parent / "static/recipes/examples/recipes.xml"
        response = self.upload("recipes.xml", path.read_bytes())
        self.assertContains(response, "Овсянка с яблоком")

    def test_rejects_invalid_uploads_whole_batch(self):
        valid = {**RECIPE, "ingredients": ["Мука"]}
        invalid_batch = json.dumps([valid, {**valid, "minutes": True}]).encode()
        bad_files = [
            ("bad.json", invalid_batch, "Рецепт №2"),
            ("bad.json", b"[]\xff", "кодировке UTF-8"),
            ("bad.txt", b"[]", "Выберите файл с расширением"),
            ("bad.xml", b"<recipes><broken></recipes>", "Ошибка XML"),
            ("bad.xml", b'<!DOCTYPE recipes [<!ENTITY e "blocked">]><recipes/>', "DOCTYPE"),
            ("big.json", b" " * (settings.MAX_RECIPE_FILE_SIZE + 1), "Размер файла превышает"),
        ]
        for name, content, message in bad_files:
            with self.subTest(name=name, message=message):
                self.assertContains(self.upload(name, content), message)
                self.assertEqual(list(self.directory.iterdir()), [])

    def test_catalog_reports_corrupt_file_and_keeps_valid_records(self):
        self.add_recipe("json")
        (self.directory / "broken.json").write_bytes(b"{")
        response = self.client.get(CATALOG, {"source": "json"})
        self.assertContains(response, "broken.json")
        self.assertContains(response, "Сырники")
        export = reverse("recipes:export", args=["xml"])
        self.assertContains(
            self.client.get(export, {"source": "json"}, follow=True),
            "Экспорт невозможен",
        )
