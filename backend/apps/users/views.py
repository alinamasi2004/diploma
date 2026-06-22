import logging
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .models import User, UserRole, OTPCode
from .serializers import RequestOTPSerializer, VerifyOTPSerializer, UserSerializer
from .sms import get_sms_provider, generate_otp_code

logger = logging.getLogger('homeservice.auth')


class RequestOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'otp'

    def post(self, request):
        serializer = RequestOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data['phone']

        # Mark previous OTPs as used
        OTPCode.objects.filter(phone=phone, is_used=False).update(is_used=True)

        code = generate_otp_code(4)
        expires_at = timezone.now() + timedelta(seconds=settings.OTP_TTL_SECONDS)
        OTPCode.objects.create(phone=phone, code=code, expires_at=expires_at)

        provider = get_sms_provider()
        provider.send_sms(phone, f'Код входа в HomeService: {code}')

        response_data = {'detail': 'Код отправлен'}
        if settings.DEBUG:
            # Dev convenience: surface code so the frontend can show it
            response_data['dev_code'] = code
        return Response(response_data)


class VerifyOTPView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'otp'

    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data['phone']
        code = serializer.validated_data['code']
        role = serializer.validated_data.get('role', UserRole.CUSTOMER)

        otp = (
            OTPCode.objects.filter(phone=phone, is_used=False)
            .order_by('-created_at').first()
        )
        if not otp or not otp.is_valid():
            return Response(
                {'error': {'code': 'invalid_otp', 'message': 'Код недействителен или истёк'}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        otp.attempts += 1
        if otp.code != code:
            otp.save(update_fields=['attempts'])
            return Response(
                {'error': {'code': 'invalid_otp', 'message': 'Неверный код'}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        otp.is_used = True
        otp.save(update_fields=['is_used', 'attempts'])

        user, created = User.objects.get_or_create(
            phone=phone,
            defaults={
                'role': role,
                'is_phone_verified': True,
            },
        )
        if not created and not user.is_phone_verified:
            user.is_phone_verified = True
            user.save(update_fields=['is_phone_verified'])

        if user.is_blocked:
            return Response(
                {'error': {'code': 'blocked', 'message': 'Аккаунт заблокирован'}},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Lazy import to avoid circular dependency
        from apps.profiles.models import Profile, MasterProfile
        Profile.objects.get_or_create(user=user)
        if user.role == UserRole.MASTER:
            MasterProfile.objects.get_or_create(user=user)

        refresh = RefreshToken.for_user(user)
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': UserSerializer(user).data,
            'is_new_user': created,
        })


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh = request.data.get('refresh')
        if refresh:
            try:
                token = RefreshToken(refresh)
                token.blacklist()
            except Exception:  # noqa: BLE001
                pass
        return Response({'detail': 'Выход выполнен'})
