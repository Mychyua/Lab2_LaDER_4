# Лабораторная работа №4 · Каталог рецептов

Продолжение каталога из Lab3. Рецепт содержит название, время, ингредиенты, приготовление и необязательную заметку. При добавлении можно выбрать SQLite или XML. Две вкладки на главной показывают содержимое выбранного источника. Поиск, редактирование и удаление доступны на вкладке SQLite.

## Запуск на Windows

В PowerShell из папки проекта выполните команды. Для запуска нужен Python 3.10 или новее.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver 8001
```

Откройте [127.0.0.1:8001](http://127.0.0.1:8001/). Если на компьютере уже есть окружение с Django, можно использовать его Python для двух последних команд. Для запуска прокомментированной копии откройте её папку и выполните те же команды.

## Что показать на защите

1. Добавьте рецепт в SQLite. Попробуйте добавить его ещё раз с тем же названием. Форма покажет ошибку. Название сравнивается после удаления крайних пробелов.
2. Найдите рецепт по части названия, ингредиента, инструкции или заметки. Во вкладке SQLite карточки обновятся без перезагрузки страницы.
3. Отредактируйте рецепт. Сначала поставьте время 0 и получите ошибку, затем сохраните допустимое значение.
4. Откройте удаление и подтвердите действие. Рецепт исчезнет из SQLite.
5. Добавьте другой рецепт в XML и откройте вкладку «Файлы XML». Скачайте пример со страницы импорта, загрузите его и убедитесь, что видны рецепты из обоих XML-файлов. Кнопка «Скачать XML» выгружает выбранный источник.

## Путь по коду

- `recipes/urls.py` связывает адреса с функциями из `views.py`.
- `recipes/models.py` описывает таблицу SQLite. Команда `migrate` создаёт её по файлу `recipes/migrations/0001_initial.py`.
- `recipes/forms.py` проверяет поля формы. Для SQLite проверяется уникальность названия, для XML выполняется проверка полей.
- `recipes/recipe_files.py` читает и записывает XML. Каждый успешный импорт и каждое добавление через форму создаёт отдельный файл в `uploads`. Для имени используется UUID.
- `recipes/static/recipes/search.js` берёт текст поиска и отправляет GET-запрос на `/search/?q=...`. Сервер отдаёт фрагмент HTML с карточками.
- `recipes/templates/recipes/` содержит страницы и фрагмент карточек. Стандартные классы Bootstrap оформляют формы, вкладки и кнопки.

Чтобы перенести свои данные из Lab3, откройте «Импорт XML» и выберите файл каталога Lab3. Он появится на вкладке «Файлы XML». Пополнять SQLite можно через форму добавления.

## Развёртывание на PythonAnywhere

1. Клонируйте ветку с каталогом рецептов в Bash-консоли PythonAnywhere.

   ```bash
   git clone --branch recipes-lab4 --single-branch https://github.com/Mychyua/Lab2_LaDER_4.git ~/Lab4_Recipes
   ```
2. Выберите доступную версию Python не ниже 3.10. Создайте виртуальное окружение, установите зависимости и задайте домен сайта в `DJANGO_HOST`. Значение переменной — домен со страницы Web без `https://`.

   ```bash
   cd ~/Lab4_Recipes
   python3.13 -m venv ~/.virtualenvs/lab4-recipes
   source ~/.virtualenvs/lab4-recipes/bin/activate
   python -m pip install -r requirements.txt
   (umask 077 && python -c 'import secrets; print(secrets.token_urlsafe(64))' > ~/.lab4-recipes-key)
   export DJANGO_HOST="USERNAME.pythonanywhere.com"
   export DJANGO_SECRET_KEY="$(cat ~/.lab4-recipes-key)"
   python manage.py migrate
   python manage.py collectstatic --noinput
   ```

   Создавайте файл ключа один раз. Для следующих обновлений используйте существующий ключ.

3. В разделе **Web → Add a new web app** выберите **Manual configuration** и ту же версию Python, что у окружения. Укажите путь к окружению `/home/USERNAME/.virtualenvs/lab4-recipes`.
4. Откройте **WSGI configuration file**, подставьте свой домен и вставьте код.

   ```python
   import os
   import sys
   from pathlib import Path

   home = Path.home()
   sys.path.insert(0, str(home / "Lab4_Recipes"))
   os.environ["DJANGO_SETTINGS_MODULE"] = "recipe_project.settings"
   os.environ["DJANGO_HOST"] = "USERNAME.pythonanywhere.com"
   os.environ["DJANGO_SECRET_KEY"] = (home / ".lab4-recipes-key").read_text().strip()

   from django.core.wsgi import get_wsgi_application

   application = get_wsgi_application()
   ```

5. Добавьте на вкладке Web правило **Static files** с URL `/static/` и путём `/home/USERNAME/Lab4_Recipes/staticfiles`. Нажмите **Reload**. Откройте сайт по HTTPS и повторите проверки из раздела для защиты.

[Официальная инструкция PythonAnywhere](https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/)
