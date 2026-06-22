from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsMaster
from apps.users.models import UserRole

from .models import Profile, MasterProfile
from .serializers import ProfileSerializer, MasterProfileSerializer, PublicMasterSerializer


class MyProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        profile, _ = Profile.objects.get_or_create(user=self.request.user)
        return profile


class MyMasterProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = MasterProfileSerializer
    permission_classes = [IsMaster]

    def get_object(self):
        mp, _ = MasterProfile.objects.get_or_create(user=self.request.user)
        return mp


class PublicMasterView(generics.RetrieveAPIView):
    serializer_class = PublicMasterSerializer
    permission_classes = [IsAuthenticated]
    queryset = MasterProfile.objects.select_related('user', 'user__profile')
    lookup_field = 'id'
