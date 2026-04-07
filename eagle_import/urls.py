from django.urls import path

from . import views


app_name = "eagle_import"

urlpatterns = [
    path("", views.project_list, name="project_list"),
    path("upload/", views.upload_project, name="upload_project"),
    path("projects/<int:project_id>/", views.project_detail, name="project_detail"),
    path("projects/<int:project_id>/parts/", views.parts_view, name="parts"),
    path("projects/<int:project_id>/parts/<int:part_id>/", views.part_detail, name="part_detail"),
    path("projects/<int:project_id>/pins/", views.pins_view, name="pins"),
    path("projects/<int:project_id>/nets/", views.nets_view, name="nets"),
    path("projects/<int:project_id>/bom/", views.bom_view, name="bom"),
    path("projects/<int:project_id>/library/", views.library_view, name="library"),
    path("projects/<int:project_id>/matches/", views.matches_view, name="matches"),
]
