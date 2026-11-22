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


# GET содержит параметры из адреса. При неизвестном source возвращаем ключ SQLite.
def selected_source(request):
    source = request.GET.get("source", "db")
    return source if source in SOURCES else "db"


# reverse строит адрес по имени маршрута. Параметр source открывает правильную вкладку после перенаправления.
def catalog_url(source="db"):
    return f"{reverse('games:catalog')}?source={source}"


# Берём q из адреса, убираем крайние пробелы и ограничиваем длину.
def search_query(request):
    return request.GET.get("q", "").strip()[:100]


# Пустой запрос возвращает весь список. re.escape позволяет искать специальные символы буквально.
def search_database(query):
    if not query:
        return BoardGame.objects.all()

    # SQLite выполняет REGEXP через Django, поэтому поиск учитывает и кириллицу.
    pattern = re.escape(query)
    # Q описывает условие для поля, | означает «или», а iregex сравнивает без учёта регистра.
    return BoardGame.objects.filter(
        Q(title__iregex=pattern) | Q(publisher__iregex=pattern)
        | Q(category__iregex=pattern) | Q(description__iregex=pattern)
    )


# Эта функция принимает уже проверенную форму. commit=False сначала даёт объект Python без записи в SQLite.
def save_database(form):
    game = form.save(commit=False)
    try:
        # У новой игры ещё нет ключа. У существующей игры ключ позволяет обновить ровно одну строку.
        if game.pk is None:
            game.save()
        else:
            values = {field: form.cleaned_data[field] for field in GAME_FIELDS}
            # update возвращает число обновлённых строк. Ноль означает, что игру успели удалить.
            if not BoardGame.objects.filter(pk=game.pk).update(**values):
                raise Http404("Игра уже удалена.")
    except IntegrityError:
        # SQLite проверяет пару полей и при одновременной отправке двух форм.
        # Проверяем именно конфликт названия и издателя. Прочие ошибки целостности передаём Django.
        duplicates = BoardGame.objects.filter(title=game.title, publisher=game.publisher)
        if not duplicates.exclude(pk=game.pk).exists():
            raise
        form.add_error(None, DUPLICATE_MESSAGE)
        return False
    return True


# require_safe допускает GET и HEAD. Представление выбирает источник и передаёт игры в шаблон.
@require_safe
def catalog(request):
    source = selected_source(request)
    query = search_query(request) if source == "db" else ""
    file_errors = []
    if source == "db":
        games = search_database(query)
    else:
        games, file_errors = load_catalog(source)

    # Словарь после имени шаблона — контекст. Его поля доступны внутри HTML, например как {{ games }}.
    return render(request, "games/catalog.html", {
        "source": source,
        "sources": SOURCES,
        "source_name": SOURCES[source],
        "games": games,
        "query": query,
        "file_errors": file_errors,
    })


# На GET показываем пустую форму. На POST создаём форму с введёнными данными, чтобы её можно было проверить.
@require_http_methods(["GET", "POST"])
def add_game(request):
    source = selected_source(request)
    form = AddGameForm(initial={"storage": source})
    if request.method == "POST":
        form = AddGameForm(request.POST)
        # cleaned_data доступен после проверки. storage определяет, в какую ветку сохранения попадёт игра.
        if form.is_valid():
            storage = form.cleaned_data["storage"]
            if storage == "db":
                saved = save_database(form)
            else:
                # В экспортируемый словарь входят только поля игры. Выбор способа сохранения остаётся настройкой формы.
                data = {field: form.cleaned_data[field] for field in GAME_FIELDS}
                try:
                    save_file(write_games([data], storage), storage)
                except OSError:
                    form.add_error(None, "Не удалось записать файл на сервере.")
                    saved = False
                else:
                    saved = True

            # После успешного POST перенаправляем браузер на GET. При обновлении страницы запись не отправится повторно.
            if saved:
                messages.success(request, f"Игра сохранена в {SOURCES[storage]}.")
                return redirect(catalog_url(storage))

    return render(request, "games/game_form.html", {"form": form, "source": source})


# Сюда обращается fetch. В ответе только фрагмент карточек, который JavaScript вставляет на страницу.
@require_safe
def search(request):
    query = search_query(request)
    return render(request, "games/results.html", {
        "games": search_database(query),
        "source": "db",
        "query": query,
    })


# pk берётся из URL. Если игры нет, Django вернёт 404. instance связывает форму с найденной строкой.
@require_http_methods(["GET", "POST"])
def edit_game(request, pk):
    game = get_object_or_404(BoardGame, pk=pk)
    form = BoardGameForm(instance=game)
    if request.method == "POST":
        # При POST текущие данные передаются в связанную форму. При ошибке возвращается эта же форма с подсказками.
        form = BoardGameForm(request.POST, instance=game)
        if form.is_valid() and save_database(form):
            messages.success(request, "Изменения сохранены.")
            return redirect(catalog_url())

    return render(request, "games/game_form.html", {"form": form, "game": game, "source": "db"})


# GET показывает страницу подтверждения. Запись удаляется только при POST с проверенным CSRF-токеном.
@require_http_methods(["GET", "POST"])
def delete_game(request, pk):
    game = get_object_or_404(BoardGame, pk=pk)
    if request.method == "POST":
        game.delete()
        messages.success(request, "Игра удалена.")
        return redirect(catalog_url())

    return render(request, "games/delete.html", {"game": game})


# request.FILES содержит файл из формы. read_games проверяет все записи, и только затем save_file его записывает.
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
                # games нужен для проверки партии целиком и подсчёта записей для сообщения об успехе.
                games = read_games(content, file_format)
                save_file(content, file_format)
            except ValidationError as error:
                form.add_error("file", error)
            except OSError:
                form.add_error("file", "Не удалось сохранить файл на сервере.")
            else:
                messages.success(request, f"Файл загружен в {FILE_FORMATS[file_format]}. Игр: {len(games)}.")
                return redirect(catalog_url(file_format))

    return render(request, "games/import.html", {"form": form})


# Формат идёт из пути URL, а источник — из параметра source. Экспорт собирает источник без фильтра поиска.
@require_safe
def export_games(request, file_format):
    if file_format not in FILE_FORMATS:
        raise Http404("Неизвестный формат файла.")

    source = selected_source(request)
    if source == "db":
        # values выдаёт словари с полями игры. Формат получается отдельным вызовом write_games().
        games = BoardGame.objects.values(*GAME_FIELDS)
    else:
        games, file_errors = load_catalog(source)
        if file_errors:
            messages.error(request, "Экспорт невозможен. Проверьте ошибки чтения файлов в каталоге.")
            return redirect(catalog_url(source))

    content_type = f"application/{file_format}; charset=utf-8"
    response = HttpResponse(write_games(games, file_format), content_type=content_type)
    # Заголовок attachment предлагает браузеру скачать ответ под именем games.json или games.xml.
    response["Content-Disposition"] = f'attachment; filename="games.{file_format}"'
    return response
