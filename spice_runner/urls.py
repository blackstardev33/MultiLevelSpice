from django.urls import path

from . import views


app_name = "spice_runner"

urlpatterns = [
    path("", views.simulation_list, name="simulation_list"),
    path("new/", views.simulation_create, name="simulation_create"),
    path("compare/", views.simulation_compare, name="simulation_compare"),
    path("<int:simulation_id>/control/", views.simulation_control, name="simulation_control"),
    path("<int:simulation_id>/", views.simulation_detail, name="simulation_detail"),
]
