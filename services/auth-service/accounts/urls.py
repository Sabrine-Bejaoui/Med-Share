from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.HealthView.as_view()),
    path("register/", views.RegisterView.as_view()),
    path("login/", views.LoginView.as_view()),
    path("refresh/", views.RefreshView.as_view()),
    path("logout/", views.LogoutView.as_view()),
    path("me/", views.MeView.as_view()),
    path("me/password/", views.PasswordChangeView.as_view()),
    path("internal/users/", views.InternalUsersView.as_view()),
    path("users/", views.UserListView.as_view()),
    path("users/<uuid:user_id>/status/", views.UserStatusView.as_view()),
    path("internal/users/<uuid:user_id>/contact/", views.InternalContactView.as_view()),
]
