from rest_framework import serializers

from .models import EmergencyIncident, SupportActionLog


class EmergencyIncidentSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyIncident
        fields = (
            'id', 'order_id', 'created_by_id', 'customer_id', 'master_id',
            'support_operator_id', 'reason', 'status', 'priority',
            'created_at', 'handled_at',
        )
        read_only_fields = fields


class SupportActionLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportActionLog
        fields = (
            'id', 'support_operator_id', 'order_id', 'incident_id', 'dispute_id',
            'action_type', 'comment', 'previous_status', 'new_status',
            'metadata', 'created_at',
        )
        read_only_fields = fields
