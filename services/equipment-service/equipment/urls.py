from django.urls import path

from . import views

urlpatterns = [
    path("", views.EquipmentListCreateView.as_view()),
    path("health/", views.HealthView.as_view()),
    path("meta/", views.MetaView.as_view()),
    path("mine/", views.MyEquipmentView.as_view()),
    path("<uuid:item_id>/", views.EquipmentDetailView.as_view()),
    path("<uuid:item_id>/withdraw/", views.WithdrawView.as_view()),
    path("<uuid:item_id>/remove/", views.RemoveView.as_view()),
    path("<uuid:item_id>/photos/", views.EquipmentPhotosView.as_view()),
    path("<uuid:item_id>/photos/<int:index>/", views.EquipmentPhotosView.as_view()),
    path("internal/<uuid:item_id>/", views.InternalEquipmentView.as_view()),
    path("internal/<uuid:item_id>/<str:action>/", views.InternalEquipmentView.as_view()),
]
