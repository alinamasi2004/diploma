import re

from rest_framework import serializers

from .models import User, UserRole


_DIGITS_RE = re.compile(r'\D')
_RU_PHONE_RE = re.compile(r'^\+7\d{10}$')


def normalize_ru_phone(value: str) -> str:
    """Приводим строку с пользовательского ввода к формату +7XXXXXXXXXX.

    Допустимые входы:
        +7 999 123-45-67
        8 (999) 123-45-67
        79991234567
        +79991234567
    """
    if not isinstance(value, str):
        raise serializers.ValidationError('Некорректный номер телефона.')
    digits = _DIGITS_RE.sub('', value.strip())
    if digits.startswith('8') and len(digits) == 11:
        digits = '7' + digits[1:]
    normalized = '+' + digits
    if not _RU_PHONE_RE.match(normalized):
        raise serializers.ValidationError(
            'Номер телефона должен быть в формате +7XXXXXXXXXX (11 цифр).'
        )
    return normalized


class RequestOTPSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)

    def validate_phone(self, value: str) -> str:
        return normalize_ru_phone(value)


class VerifyOTPSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)
    code = serializers.CharField(max_length=8)
    role = serializers.ChoiceField(
        choices=[(UserRole.CUSTOMER, 'customer'), (UserRole.MASTER, 'master')],
        required=False,
    )

    def validate_phone(self, value: str) -> str:
        return normalize_ru_phone(value)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            'id', 'phone', 'role', 'is_phone_verified', 'is_blocked',
            'is_active', 'created_at',
        )
        read_only_fields = fields
