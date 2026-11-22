from django.urls import path

from . import views


app_name = "recipes"
urlpatterns = [
    path("", views.catalog, name="catalog"),
    path("search/", views.search, name="search"),
    path("recipe/<int:pk>/edit/", views.edit_recipe, name="edit"),
    path("recipe/<int:pk>/delete/", views.delete_recipe, name="delete"),
    path("import/", views.import_recipes, name="import"),
    path("export/<str:file_format>/", views.export_recipes, name="export"),
]
