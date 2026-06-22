from django.contrib import admin

from .models import Dispute, DisputeJudge


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'opened_by', 'status', 'resolution', 'created_at', 'resolved_at')
    list_filter = ('status', 'resolution')


@admin.register(DisputeJudge)
class DisputeJudgeAdmin(admin.ModelAdmin):
    list_display = ('id', 'dispute', 'master', 'vote', 'voted_at')
    list_filter = ('vote',)
