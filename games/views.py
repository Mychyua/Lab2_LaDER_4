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

from .forms import AddGameForm, BoardGameForm, DUPLICATE_MESSAGE, FILE_FORMATS, SOURCES, UploadForm
from .game_files import GAME_FIELDS, load_catalog, read_games, save_file, write_games
from .models import BoardGame


CATALOG_SOURCES = {"all": "Все источники", **SOURCES}


def selected_source(request):
    source = request.GET.get("source", "db")
    return source if source in CATALOG_SOURCES else "db"


def catalog_url(source="db"):
    return f"{reverse('games:catalog')}?source={source}"


def search_query(request):
    return request.GET.get("q", "").strip()[:100]


def search_database(query):
    if not query:
        return BoardGame.objects.all()

    # SQLite выполняет REGEXP через Django, поэтому поиск учитывает и кириллицу.
    pattern = re.escape(query)
    return BoardGame.objects.filter(
        Q(title__iregex=pattern) | Q(publisher__iregex=pattern)
        | Q(category__iregex=pattern) | Q(description__iregex=pattern)
    )


def load_all_games():
    games = [
        {**game, "source_label": SOURCES["db"]}
        for game in BoardGame.objects.values("pk", *GAME_FIELDS)
    ]
    errors = []
    for file_format, label in FILE_FORMATS.items():
        records, file_errors = load_catalog(file_format)
        games.extend({**game, "source_label": label} for game in records)
        errors.extend(file_errors)
    return games, errors


def save_database(form):
    game = form.save(commit=False)
    try:
        if game.pk is None:
            game.save()
        else:
            values = {field: form.cleaned_data[field] for field in GAME_FIELDS}
            if not BoardGame.objects.filter(pk=game.pk).update(**values):
                raise Http404("Игра уже удалена.")
    except IntegrityError:
        # SQLite проверяет пару полей и при одновременной отправке двух форм.
        duplicates = BoardGame.objects.filter(title=game.title, publisher=game.publisher)
        if not duplicates.exclude(pk=game.pk).exists():
            raise
        form.add_error(None, DUPLICATE_MESSAGE)
        return False
    return True


@require_safe
def catalog(request):
    source = selected_source(request)
    query = search_query(request) if source == "db" else ""
    file_errors = []
    if source == "db":
        games = search_database(query)
    elif source == "all":
        games, file_errors = load_all_games()
    else:
        games, file_errors = load_catalog(source)

    return render(request, "games/catalog.html", {
        "source": source,
        "sources": CATALOG_SOURCES,
        "export_label": "Экспорт всех источников" if source == "all" else f"Экспорт из {SOURCES[source]}",
        "games": games,
        "query": query,
        "file_errors": file_errors,
    })


@require_http_methods(["GET", "POST"])
def add_game(request):
    source = selected_source(request)
    initial_storage = "db" if source == "all" else source
    form = AddGameForm(initial={"storage": initial_storage})
    if request.method == "POST":
        form = AddGameForm(request.POST)
        if form.is_valid():
            storage = form.cleaned_data["storage"]
            if storage == "db":
                saved = save_database(form)
            else:
                data = {field: form.cleaned_data[field] for field in GAME_FIELDS}
                try:
                    save_file(write_games([data], storage), storage)
                except OSError:
                    form.add_error(None, "Не удалось записать файл на сервере.")
                    saved = False
                else:
                    saved = True

            if saved:
                messages.success(request, f"Игра сохранена в {SOURCES[storage]}.")
                return redirect(catalog_url("all" if source == "all" else storage))

    return render(request, "games/form.html", {
        "form": form,
        "heading": "Добавление игры",
        "description": "Укажите параметры партии и выберите, куда сохранить игру.",
        "submit_label": "Сохранить игру",
        "back_url": catalog_url(source),
    })


@require_safe
def search(request):
    query = search_query(request)
    return render(request, "games/results.html", {
        "games": search_database(query),
        "source": "db",
        "query": query,
    })


@require_http_methods(["GET", "POST"])
def edit_game(request, pk):
    game = get_object_or_404(BoardGame, pk=pk)
    back_url = catalog_url("all" if selected_source(request) == "all" else "db")
    form = BoardGameForm(instance=game)
    if request.method == "POST":
        form = BoardGameForm(request.POST, instance=game)
        if form.is_valid() and save_database(form):
            messages.success(request, "Изменения сохранены.")
            return redirect(back_url)

    return render(request, "games/form.html", {
        "form": form,
        "heading": "Редактирование игры",
        "description": "Изменения будут сохранены в SQLite.",
        "submit_label": "Сохранить изменения",
        "back_url": back_url,
    })


@require_http_methods(["GET", "POST"])
def delete_game(request, pk):
    game = get_object_or_404(BoardGame, pk=pk)
    from_all = selected_source(request) == "all"
    if request.method == "POST":
        game.delete()
        messages.success(request, "Игра удалена.")
        return redirect(catalog_url("all" if from_all else "db"))

    return render(request, "games/delete.html", {
        "game": game,
        "back_url": catalog_url("all") if from_all else reverse("games:catalog"),
    })


@require_http_methods(["GET", "POST"])
def import_games(request):
    form = UploadForm()
    if request.method == "POST":
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            upload = form.cleaned_data["file"]
            file_format = Path(upload.name).suffix.lower()[1:]
            try:
                content = upload.read()
                games = read_games(content, file_format)
                save_file(content, file_format)
            except ValidationError as error:
                form.add_error("file", error)
            except OSError:
                form.add_error("file", "Не удалось сохранить файл на сервере.")
            else:
                messages.success(request, f"Файл загружен в {FILE_FORMATS[file_format]}. Игр: {len(games)}.")
                return redirect(catalog_url(file_format))

    return render(request, "games/form.html", {
        "form": form,
        "heading": "Импорт игр",
        "description": "Игры появятся в источнике JSON или XML в зависимости от формата файла.",
        "submit_label": "Загрузить файл",
        "back_url": reverse("games:catalog"),
        "show_examples": True,
    })


@require_safe
def export_games(request, file_format):
    if file_format not in FILE_FORMATS:
        raise Http404("Неизвестный формат файла.")

    source = selected_source(request)
    if source == "db":
        games = BoardGame.objects.values(*GAME_FIELDS)
    else:
        games, file_errors = load_all_games() if source == "all" else load_catalog(source)
        if file_errors:
            messages.error(request, "Экспорт невозможен. Проверьте ошибки чтения файлов в каталоге.")
            return redirect(catalog_url(source))
        if source == "all":
            games = [{field: game[field] for field in GAME_FIELDS} for game in games]

    content_type = f"application/{file_format}; charset=utf-8"
    response = HttpResponse(write_games(games, file_format), content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="games.{file_format}"'
    return response
