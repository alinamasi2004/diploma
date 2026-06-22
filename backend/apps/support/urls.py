from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    EmergencyIncidentViewSet,
    SupportActionLogListView,
    SupportBlockUserView,
)
from .views_extra import SupportDisputeResolveView

router = DefaultRouter()
router.register(r'support/incidents', EmergencyIncidentViewSet, basename='incident')

urlpatterns = router.urls + [
    path('support/action-log/', SupportActionLogListView.as_view(), name='support-action-log'),
    path('support/block-user/', SupportBlockUserView.as_view(), name='support-block-user'),
    path('support/disputes/<int:id>/resolve/', SupportDisputeResolveView.as_view(), name='support-dispute-resolve'),
]
