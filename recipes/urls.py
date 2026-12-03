from django.urls import path

from . import views


urlpatterns = [
    path("", views.catalog, name="catalog"),
    path("add/", views.add_recipe, name="add_recipe"),
    path("search/", views.search, name="search"),
    path("recipes/<int:pk>/edit/", views.edit_recipe, name="edit_recipe"),
    path("recipes/<int:pk>/delete/", views.delete_recipe, name="delete_recipe"),
    path("import/", views.import_recipes, name="import_recipes"),
    path("export/xml/", views.export_recipes, name="export_recipes"),
]
