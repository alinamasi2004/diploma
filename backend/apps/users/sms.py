"""SMS provider abstraction.

In dev mode the OTP is logged to console. In production an adapter for a
real SMS provider should be plugged in.
"""
import logging
import random
from abc import ABC, abstractmethod

from django.conf import settings

logger = logging.getLogger('homeservice.sms')


class SMSProvider(ABC):
    @abstractmethod
    def send_sms(self, phone: str, message: str) -> bool:
        ...


class DevSMSProvider(SMSProvider):
    """Logs SMS messages instead of sending them."""

    def send_sms(self, phone: str, message: str) -> bool:
        logger.info('[DEV-SMS] to %s: %s', phone, message)
        return True


class ProductionSMSProvider(SMSProvider):
    """Stub for a real SMS provider integration."""

    def send_sms(self, phone: str, message: str) -> bool:
        raise NotImplementedError('Plug in a real provider here.')


def get_sms_provider() -> SMSProvider:
    if settings.SMS_PROVIDER == 'dev':
        return DevSMSProvider()
    return ProductionSMSProvider()


def generate_otp_code(length: int = 4) -> str:
    return ''.join(str(random.randint(0, 9)) for _ in range(length))
