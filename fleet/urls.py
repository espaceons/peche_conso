from django.urls import path
from . import views

app_name = "fleet"

urlpatterns = [
    path("excursions/", views.excursion_list, name="excursion_list"),
    path("excursions/new/", views.excursion_create, name="excursion_create"),
    path("excursions/export.csv", views.excursion_export_csv, name="excursion_export_csv"),
    path("excursions/<int:pk>/", views.excursion_detail, name="excursion_detail"),
    path("excursions/<int:pk>/depenses/add/", views.depense_add, name="depense_add"),
    path("excursions/<int:pk>/captures/add/", views.capture_add, name="capture_add"),
    path("excursions/<int:pk>/close/", views.excursion_close, name="excursion_close"),
    path("maintenance/", views.maintenance_list, name="maintenance_list"),

    path("bateaux/", views.bateau_list, name="bateau_list"),
    path("bateaux/new/", views.bateau_create, name="bateau_create"),
    path("bateaux/<int:pk>/edit/", views.bateau_update, name="bateau_update"),
]