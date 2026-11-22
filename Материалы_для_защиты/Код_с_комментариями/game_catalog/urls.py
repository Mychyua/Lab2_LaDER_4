from django.contrib import admin
from django.urls import include, path


# Основной список адресов. Пустой префикс передаёт запросы к сайту в games.urls, /admin/ открывает админку.
urlpatterns = [
    path("", include("games.urls")),
    path("admin/", admin.site.urls),
]
