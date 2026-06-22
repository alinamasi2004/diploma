from rest_framework import serializers

from .models import Payment, Payout


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = (
            'id', 'order_id', 'customer_id', 'amount', 'refunded_amount',
            'provider', 'status', 'held_at', 'captured_at', 'refunded_at',
            'created_at', 'updated_at',
        )
        read_only_fields = fields


class PayoutSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payout
        fields = (
            'id', 'order_id', 'master_id', 'amount', 'status',
            'scheduled_at', 'paid_at', 'created_at',
        )
        read_only_fields = fields
