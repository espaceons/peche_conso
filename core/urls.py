from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("", views.landing_page, name="landing"),
    path("login/", views.CoreLoginView.as_view(), name="login"),
    path("logout/", views.CoreLogoutView.as_view(), name="logout"),
    path("profile/", views.profile_view, name="profile"),
    path("audit/", views.audit_log_list, name="audit_log_list"),
]