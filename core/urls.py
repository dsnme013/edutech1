# core/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path("login/", views.login_page, name="login-page"),      # optional separate page
    # path("api/login/", views.login_api, name="login-api"),    # modal posts here
    path("api/login/", views.api_login, name="api-login"),
    # path("logout/", views.logout_view, name="logout"),
    path("logout/", views.api_logout, name="logout"),
    path("whoami/", views.whoami, name="whoami"),
]
