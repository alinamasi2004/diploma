"""Payment provider abstraction.

Card data is NEVER stored locally. The provider only returns its own
opaque identifiers, which we keep on the Payment row.
"""
import logging
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings

logger = logging.getLogger('homeservice.payments')


@dataclass
class ProviderResult:
    success: bool
    provider_payment_id: str = ''
    metadata: dict | None = None


class PaymentProvider(ABC):
    @abstractmethod
    def hold(self, amount: Decimal, order_id: int) -> ProviderResult: ...

    @abstractmethod
    def capture(self, provider_payment_id: str) -> ProviderResult: ...

    @abstractmethod
    def refund(self, provider_payment_id: str, amount: Decimal) -> ProviderResult: ...

    @abstractmethod
    def payout(self, amount: Decimal, master_id: int) -> ProviderResult: ...


class MockPaymentProvider(PaymentProvider):
    def hold(self, amount, order_id):
        pid = f'mock-{uuid.uuid4()}'
        logger.info('Mock hold %.2f for order %s -> %s', amount, order_id, pid)
        return ProviderResult(success=True, provider_payment_id=pid, metadata={'mock': True})

    def capture(self, provider_payment_id):
        logger.info('Mock capture %s', provider_payment_id)
        return ProviderResult(success=True, provider_payment_id=provider_payment_id, metadata={'captured': True})

    def refund(self, provider_payment_id, amount):
        logger.info('Mock refund %.2f for %s', amount, provider_payment_id)
        return ProviderResult(success=True, provider_payment_id=provider_payment_id, metadata={'refunded': str(amount)})

    def payout(self, amount, master_id):
        pid = f'payout-{uuid.uuid4()}'
        logger.info('Mock payout %.2f -> master %s [%s]', amount, master_id, pid)
        return ProviderResult(success=True, provider_payment_id=pid, metadata={'paid': True})


class YooKassaProvider(PaymentProvider):
    """Stub. Implement using yookassa SDK on the production deployment."""

    def hold(self, amount, order_id):
        raise NotImplementedError('YooKassa integration is not part of MVP.')

    def capture(self, provider_payment_id):
        raise NotImplementedError

    def refund(self, provider_payment_id, amount):
        raise NotImplementedError

    def payout(self, amount, master_id):
        raise NotImplementedError


def get_payment_provider() -> PaymentProvider:
    if settings.PAYMENT_PROVIDER == 'yookassa':
        return YooKassaProvider()
    return MockPaymentProvider()
