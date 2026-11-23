@echo off
setlocal
pushd "%~dp0" || exit /b 1

".venv\Scripts\python.exe" manage.py migrate --noinput --settings=game_catalog.settings && ".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8001 --settings=game_catalog.settings
set "result=%errorlevel%"

popd
if not "%result%"=="0" (
    echo See README.md for setup instructions.
    pause
)
exit /b %result%
