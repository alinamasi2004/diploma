from django.urls import path

from .views import MyProfileView, MyMasterProfileView, PublicMasterView

urlpatterns = [
    path('profile/me/', MyProfileView.as_view(), name='profile-me'),
    path('masters/me/', MyMasterProfileView.as_view(), name='master-me'),
    path('masters/<int:id>/', PublicMasterView.as_view(), name='master-detail'),
]
