from rest_framework import serializers

from .models import Dispute, DisputeJudge


class DisputeJudgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DisputeJudge
        fields = ('id', 'master_id', 'vote', 'comment', 'assigned_at', 'voted_at')
        read_only_fields = fields


class DisputeSerializer(serializers.ModelSerializer):
    judges = DisputeJudgeSerializer(many=True, read_only=True)

    class Meta:
        model = Dispute
        fields = (
            'id', 'order_id', 'opened_by_id', 'reason', 'comment',
            'status', 'resolution', 'created_at', 'resolved_at', 'judges',
        )
        read_only_fields = fields
