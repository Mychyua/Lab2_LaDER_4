from django.urls import path

from . import views


app_name = "games"
urlpatterns = [
    path("", views.catalog, name="catalog"),
    path("games/add/", views.add_game, name="add"),
    path("search/", views.search, name="search"),
    path("games/<int:pk>/edit/", views.edit_game, name="edit"),
    path("games/<int:pk>/delete/", views.delete_game, name="delete"),
    path("import/", views.import_games, name="import"),
    path("export/<str:file_format>/", views.export_games, name="export"),
]
