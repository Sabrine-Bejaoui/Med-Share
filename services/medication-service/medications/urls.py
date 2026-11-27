from django.urls import path

from . import views

urlpatterns = [
    path("", views.MedicationListCreateView.as_view()),
    path("health/", views.HealthView.as_view()),
    path("meta/", views.MetaView.as_view()),
    path("mine/", views.MyDonationsView.as_view()),
    path("review-queue/", views.ReviewQueueView.as_view()),
    path("<uuid:med_id>/", views.MedicationDetailView.as_view()),
    path("<uuid:med_id>/validate/", views.ValidateView.as_view()),
    path("<uuid:med_id>/reject/", views.RejectView.as_view()),
    path("<uuid:med_id>/withdraw/", views.WithdrawView.as_view()),
    path("<uuid:med_id>/photos/", views.MedicationPhotosView.as_view()),
    path("<uuid:med_id>/photos/<int:index>/", views.MedicationPhotosView.as_view()),
    path("internal/<uuid:med_id>/", views.InternalMedicationView.as_view()),
    path("internal/<uuid:med_id>/<str:action>/", views.InternalMedicationView.as_view()),
]
