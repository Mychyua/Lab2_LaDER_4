import re

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe

from .forms import AddRecipeForm, DUPLICATE_MESSAGE, RecipeForm, SOURCES, UploadForm
from .models import Recipe
from .recipe_files import load_xml, save_xml, write_xml


def selected_source(request):
    source = request.GET.get("source", "db")
    return source if source in SOURCES else "db"


def catalog_url(source):
    return f"{reverse('catalog')}?source={source}"


def search_query(request):
    return request.GET.get("q", "").strip()[:100]


def search_database(query):
    if not query:
        return Recipe.objects.all()
    pattern = re.escape(query)
    return Recipe.objects.filter(
        Q(title__iregex=pattern)
        | Q(ingredients__iregex=pattern)
        | Q(instructions__iregex=pattern)
        | Q(notes__iregex=pattern)
    )


def save_database(form):
    try:
        if form.instance.pk is None:
            form.save()
        elif not Recipe.objects.filter(pk=form.instance.pk).update(**form.cleaned_data):
            raise Http404("Рецепт уже удалён.")
    except IntegrityError:
        form.add_error("title", DUPLICATE_MESSAGE)
        return False
    return True


@require_safe
def catalog(request):
    source = selected_source(request)
    query = ""
    errors = []
    if source == "db":
        query = search_query(request)
        recipes = search_database(query)
    else:
        recipes, errors = load_xml()
    return render(request, "recipes/catalog.html", {
        "source": source, "query": query, "recipes": recipes, "errors": errors,
    })


@require_safe
def search(request):
    query = search_query(request)
    return render(request, "recipes/results.html", {
        "recipes": search_database(query), "source": "db", "query": query,
    })


@require_http_methods(["GET", "POST"])
def add_recipe(request):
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
                    save_xml(write_xml([form.cleaned_data]))
                except (ValidationError, OSError):
                    form.add_error(None, "Не удалось сохранить рецепт в XML.")
                    saved = False
                else:
                    saved = True
            if saved:
                messages.success(request, f"Рецепт сохранён в {SOURCES[storage]}.")
                return redirect(catalog_url(storage))
    return render(request, "recipes/form.html", {
        "form": form, "heading": "Новый рецепт", "submit": "Сохранить",
        "back_url": catalog_url(source),
    })


@require_http_methods(["GET", "POST"])
def edit_recipe(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    form = RecipeForm(instance=recipe)
    if request.method == "POST":
        form = RecipeForm(request.POST, instance=recipe)
        if form.is_valid() and save_database(form):
            messages.success(request, "Рецепт обновлён.")
            return redirect(catalog_url("db"))
    return render(request, "recipes/form.html", {
        "form": form, "heading": "Редактирование рецепта", "submit": "Сохранить",
        "back_url": catalog_url("db"),
    })


@require_http_methods(["GET", "POST"])
def delete_recipe(request, pk):
    recipe = get_object_or_404(Recipe, pk=pk)
    if request.method == "POST":
        recipe.delete()
        messages.success(request, "Рецепт удалён.")
        return redirect(catalog_url("db"))
    return render(request, "recipes/delete.html", {"recipe": recipe})


@require_http_methods(["GET", "POST"])
def import_recipes(request):
    form = UploadForm()
    if request.method == "POST":
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                count = save_xml(form.cleaned_data["file"].read())
            except ValidationError as error:
                form.add_error("file", error)
            except OSError:
                form.add_error("file", "Не удалось сохранить файл.")
            else:
                messages.success(request, f"XML загружен. Рецептов: {count}.")
                return redirect(catalog_url("xml"))
    return render(request, "recipes/form.html", {
        "form": form, "heading": "Импорт XML", "submit": "Загрузить",
        "back_url": catalog_url("xml"), "upload": True,
    })


@require_safe
def export_recipes(request):
    if selected_source(request) == "db":
        recipes = Recipe.objects.values(*RecipeForm.Meta.fields)
    else:
        recipes, errors = load_xml()
        if errors:
            return HttpResponseBadRequest("Проверьте ошибки чтения XML в каталоге.")
    response = HttpResponse(write_xml(recipes), content_type="application/xml; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="recipes.xml"'
    return response
