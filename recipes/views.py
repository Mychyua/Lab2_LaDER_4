import re
from pathlib import Path

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe

from .forms import AddRecipeForm, DUPLICATE_MESSAGE, FILE_FORMATS, RecipeForm, SOURCES, UploadForm
from .models import Recipe
from .recipe_files import RECIPE_FIELDS, load_catalog, read_recipes, save_file, write_recipes


def selected_source(request):
    source = request.GET.get("source", "db")
    return source if source in SOURCES else "db"


def catalog_url(source="db"):
    return f"{reverse('recipes:catalog')}?source={source}#recipes"


def search_query(request):
    return request.GET.get("q", "").strip()[:100]


def search_database(query):
    if not query:
        return Recipe.objects.all()

    # SQLite выполняет REGEXP через Django, поэтому поиск учитывает и кириллицу.
    pattern = re.escape(query)
    return Recipe.objects.filter(
        Q(title__iregex=pattern) | Q(ingredients__iregex=pattern) | Q(instructions__iregex=pattern)
    )


def save_database(form):
    recipe = form.save(commit=False)
    try:
        if recipe.pk is None:
            recipe.save()
        else:
            values = {field: form.cleaned_data[field] for field in RECIPE_FIELDS}
            if not Recipe.objects.filter(pk=recipe.pk).update(**values):
                raise Http404("Рецепт уже удалён.")
    except IntegrityError:
        # Ограничение SQLite сработает, даже если дубль записали после проверки формы.
        values = {field: form.cleaned_data[field] for field in RECIPE_FIELDS}
        if not Recipe.objects.filter(**values).exclude(pk=recipe.pk).exists():
            raise
        form.add_error(None, DUPLICATE_MESSAGE)
        return False
    return True


@require_http_methods(["GET", "POST"])
def catalog(request):
    source = selected_source(request)
    form = AddRecipeForm(initial={"storage": source})
    if request.method == "POST":
        form = AddRecipeForm(request.POST)
        if form.is_valid():
            storage = form.cleaned_data["storage"]
            if storage == "db":
                saved = save_database(form)
            else:
                try:
                    recipe = {field: form.cleaned_data[field] for field in RECIPE_FIELDS}
                    save_file(write_recipes([recipe], storage), storage)
                except OSError:
                    form.add_error(None, "Не удалось записать файл на сервере.")
                    saved = False
                else:
                    saved = True

            if saved:
                messages.success(request, f"Рецепт сохранён в {SOURCES[storage]}.")
                return redirect(catalog_url(storage))

    query = search_query(request) if source == "db" else ""
    file_errors = []
    if source == "db":
        recipes = search_database(query)
    else:
        recipes, file_errors = load_catalog(source)

    return render(request, "recipes/catalog.html", {
        "form": form,
        "source": source,
        "sources": SOURCES,
        "source_name": SOURCES[source],
        "recipes": recipes,
        "query": query,
        "file_errors": file_errors,
    })


@require_safe
def search(request):
    query = search_query(request)
    return render(request, "recipes/results.html", {
        "recipes": search_database(query),
        "source": "db",
        "query": query,
    })


@require_http_methods(["GET", "POST"])
def edit_recipe(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    form = RecipeForm(instance=recipe)
    if request.method == "POST":
        form = RecipeForm(request.POST, instance=recipe)
        if form.is_valid() and save_database(form):
            messages.success(request, "Изменения сохранены.")
            return redirect(catalog_url())

    return render(request, "recipes/edit.html", {"form": form, "recipe": recipe})


@require_http_methods(["GET", "POST"])
def delete_recipe(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    if request.method == "POST":
        recipe.delete()
        messages.success(request, "Рецепт удалён.")
        return redirect(catalog_url())

    return render(request, "recipes/delete.html", {"recipe": recipe})


@require_http_methods(["GET", "POST"])
def import_recipes(request):
    form = UploadForm()
    if request.method == "POST":
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            upload = form.cleaned_data["file"]
            file_format = Path(upload.name).suffix.lower()[1:]
            try:
                content = upload.read()
                recipes = read_recipes(content, file_format)
                save_file(content, file_format)
            except ValidationError as error:
                form.add_error("file", error)
            except OSError:
                form.add_error("file", "Не удалось сохранить файл на сервере.")
            else:
                messages.success(request, f"Файл загружен в {FILE_FORMATS[file_format]}. Рецептов: {len(recipes)}.")
                return redirect(catalog_url(file_format))

    return render(request, "recipes/import.html", {"form": form})


@require_safe
def export_recipes(request, file_format):
    if file_format not in FILE_FORMATS:
        raise Http404("Неизвестный формат файла.")

    source = selected_source(request)
    if source == "db":
        recipes = Recipe.objects.values(*RECIPE_FIELDS)
    else:
        recipes, file_errors = load_catalog(source)
        if file_errors:
            messages.error(request, "Экспорт невозможен. Проверьте ошибки чтения файлов в каталоге.")
            return redirect(catalog_url(source))

    content_type = f"application/{file_format}; charset=utf-8"
    response = HttpResponse(write_recipes(recipes, file_format), content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="recipes.{file_format}"'
    return response
