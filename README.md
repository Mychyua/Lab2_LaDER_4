# Полка игр · лабораторная работа №4

Учебный каталог настольных игр на Django. Игра содержит название, издателя, жанр, диапазон игроков, длительность партии и описание. Проект использует Python, Django 5.2 LTS, SQLite, Bootstrap 5.3 и JavaScript с `fetch`.

## Возможности

- Каталог карточек на главной, отдельная форма добавления и переключение между SQLite, JSON и XML.
- Проверка заполнения полей, числовых границ и диапазона игроков. В SQLite одинаковая пара «название и издатель» считается дубликатом после удаления крайних пробелов.
- Поиск по названию, издателю, жанру и описанию в SQLite без перезагрузки страницы.
- Редактирование и удаление с подтверждением для записей SQLite.
- Импорт JSON и XML до 1 МБ. Загруженный файл пополняет каталог своего формата. На странице импорта есть примеры.
- Экспорт всего выбранного источника в JSON или XML. Поиск меняет список на экране, а экспорт собирает источник целиком.

## Локальный запуск в Windows

В VS Code откройте папку `Lab4_LaDER`, затем **Терминал → Создать терминал**. Нужен Python 3.10–3.14. На этом компьютере проект проверен с Python 3.14.3.

Для первого запуска после клонирования:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

В рабочей копии окружение и зависимости уже установлены. Если открыт терминал со старым сервером, остановите его через **Ctrl+C**. Затем запустите `runserver` из папки проекта и откройте [каталог](http://127.0.0.1:8000/). Если порт занят, передайте `127.0.0.1:8001` команде `runserver` и откройте этот адрес.

Если команда `py` недоступна, используйте `python -m venv .venv` с установленным Python. Способ запуска по полному пути есть в [памятке по инструментам](Материалы_для_защиты/ЧТО_НУЖНО_ДЛЯ_РАБОТЫ.md). Команды с `.venv\Scripts\python.exe` работают без активации окружения.

## Проверка на защите

1. Нажмите «Добавить игру» и сохраните запись в SQLite. Повторите ввод с теми же названием и издателем, изменив длительность. Форма должна сообщить о дубликате.
2. Введите часть издателя, жанра или слова из описания в поиск. Попробуйте другой регистр и слово, которого нет в каталоге.
3. Нажмите «Изменить». Попробуйте указать от 5 до 2 игроков, проверьте ошибку рядом с максимумом, затем сохраните допустимые значения.
4. Откройте удаление и нажмите «Отмена». Проверьте карточку, затем подтвердите удаление.
5. Сохраните игры в JSON и XML и проверьте их на соответствующих вкладках.
6. Скачайте один из примеров со страницы импорта и загрузите его. Проверьте карточки и скачайте выбранный источник в любом формате.
7. Загрузите копию примера с нарушенным синтаксисом и проверьте сообщение формы.

Автоматические проверки:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

Тесты используют временную SQLite и временную папку файлов. Для работы с Django Admin создайте администратора командой `manage.py createsuperuser` через тот же интерпретатор и откройте [админку](http://127.0.0.1:8000/admin/).

## Публикация кода на GitHub

Локальный репозиторий использует ветку `main`. Для публикации после проверки проекта:

1. Создайте пустой репозиторий на GitHub, например `Lab4_LaDER`. Пропустите добавление README, лицензии и `.gitignore` при создании.
2. Скопируйте HTTPS-адрес репозитория и подставьте его вместо примера в командах ниже. Посмотрите историю и проверьте адрес перед отправкой.
3. При запросе Git Credential Manager войдите в свой аккаунт GitHub.

```powershell
git status
git log --oneline -5
git remote add origin https://github.com/USERNAME/Lab4_LaDER.git
git remote -v
git push -u origin main
```

Если `origin` уже настроен, проверьте его через `git remote -v` и при необходимости обновите через `git remote set-url origin АДРЕС`. Git исключает локальное окружение, `db.sqlite3`, папку `game_uploads`, собранную статику и `.env`. В репозитории есть миграции и примеры файлов.

[Официальная инструкция GitHub](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)

## Публикация на PythonAnywhere

1. Войдите в PythonAnywhere с бесплатным аккаунтом. В разделе **Web → Add a new web app** выберите **Manual configuration** и Python 3.13. Проверьте доступную версию в **Account → System image**. Для Python 3.13 подходит образ `innit`. Скопируйте домен, указанный на вкладке **Web**. [Версии Python на PythonAnywhere](https://help.pythonanywhere.com/pages/PythonVersions/)
2. Откройте **Consoles → Bash**. После публикации кода склонируйте репозиторий. Замените `USERNAME` на владельца репозитория GitHub. Для закрытого репозитория настройте доступ на хостинге или загрузите архив исходников через **Files** и распакуйте его в ту же папку. Файл `manage.py` должен оказаться непосредственно в `~/Lab4_LaDER`.

   ```bash
   git clone https://github.com/USERNAME/Lab4_LaDER.git ~/Lab4_LaDER
   cd ~/Lab4_LaDER
   python3.13 -m venv ~/.virtualenvs/lab4
   source ~/.virtualenvs/lab4/bin/activate
   python -m pip install -r requirements.txt
   ```

3. Создайте приватный файл ключа один раз. Замените `USERNAME.pythonanywhere.com` на домен со вкладки **Web** без `https://`. Секрет для Django хранится в домашней папке аккаунта, вне Git-репозитория.

   ```bash
   (umask 077 && python -c 'import secrets; print(secrets.token_urlsafe(64))' > ~/.lab4-secret)
   export DJANGO_HOST="USERNAME.pythonanywhere.com"
   export DJANGO_SECRET_KEY="$(cat ~/.lab4-secret)"
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py check --deploy
   ```

   `check --deploy` может показать `security.W021`, поскольку проект использует HSTS с ограниченным сроком и без предварительной загрузки. Для админки дополнительно выполните `python manage.py createsuperuser`.

4. На вкладке **Web** укажите путь к окружению `/home/USERNAME/.virtualenvs/lab4`. В **Source code** и **Working directory** укажите `/home/USERNAME/Lab4_LaDER`. Здесь `USERNAME` обозначает логин PythonAnywhere.
5. На вкладке **Web → Code** откройте **WSGI configuration file**. Замените его содержимое следующим кодом. Впишите свой логин и домен PythonAnywhere.

   ```python
   import os
   import sys
   from pathlib import Path

   account_home = Path("/home/USERNAME")
   sys.path.insert(0, str(account_home / "Lab4_LaDER"))
   os.environ["DJANGO_SETTINGS_MODULE"] = "game_catalog.settings"
   os.environ["DJANGO_HOST"] = "USERNAME.pythonanywhere.com"
   os.environ["DJANGO_SECRET_KEY"] = (account_home / ".lab4-secret").read_text(
       encoding="utf-8"
   ).strip()

   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
   ```

6. В разделе **Static files** добавьте URL `/static/` и путь `/home/USERNAME/Lab4_LaDER/staticfiles`. Включите **Force HTTPS** и нажмите **Reload**. [Настройка статики](https://help.pythonanywhere.com/pages/DjangoStaticFiles/), [HTTPS](https://help.pythonanywhere.com/pages/ForcingHTTPS/)
7. Откройте HTTPS-адрес сайта и повторите проверки каталога, поиска, сохранения и импорта. При ошибке откройте **Error log** на вкладке **Web**. Бесплатное приложение имеет месячный срок действия. Проверьте дату окончания на вкладке **Web** и продлевайте доступность перед защитой. [Бесплатный тариф](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/)

При обновлении кода выполните `git pull`, активируйте окружение, установите зависимости, примените миграции, заново выполните `collectstatic` и нажмите **Reload**. Данные сайта общие для посетителей. Для защиты используйте демонстрационные игры. Чтобы перенести игры с компьютера, скачайте их из каталога и загрузите в файловый источник на хостинге.

[Официальная инструкция PythonAnywhere по развёртыванию существующего Django-проекта](https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/)

## Материалы для самостоятельного изучения

- [Объяснение проекта и подготовка к защите](Материалы_для_защиты/ОБЪЯСНЕНИЕ_ПРОЕКТА.md)
- [Программы, установка и команды PowerShell](Материалы_для_защиты/ЧТО_НУЖНО_ДЛЯ_РАБОТЫ.md)
- [Код с комментариями и порядок чтения](Материалы_для_защиты/README.md)
