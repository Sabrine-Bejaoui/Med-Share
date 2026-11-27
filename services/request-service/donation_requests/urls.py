from django.urls import path

from . import views

urlpatterns = [
    path("", views.RequestCreateView.as_view()),
    path("health/", views.HealthView.as_view()),
    path("mine/", views.MyRequestsView.as_view()),
    path("incoming/", views.IncomingRequestsView.as_view()),
    path("all/", views.AdminListView.as_view()),
    path("conversations/", views.ConversationListView.as_view()),
    path("conversations/unread/", views.UnreadCountView.as_view()),
    path("<uuid:request_id>/", views.RequestDetailView.as_view()),
    path("<uuid:request_id>/messages/", views.MessagesView.as_view()),
    path("<uuid:request_id>/approve/", views.ApproveView.as_view()),
    path("<uuid:request_id>/reject/", views.RejectView.as_view()),
    path("<uuid:request_id>/cancel/", views.CancelView.as_view()),
    path("<uuid:request_id>/complete/", views.CompleteView.as_view()),
    path("internal/<uuid:request_id>/", views.InternalRequestView.as_view()),
]
