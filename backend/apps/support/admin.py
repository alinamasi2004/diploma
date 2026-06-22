from django.contrib import admin

from .models import EmergencyIncident, SupportActionLog


@admin.register(EmergencyIncident)
class EmergencyIncidentAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'priority', 'status', 'created_by', 'support_operator', 'created_at')
    list_filter = ('status', 'priority')


@admin.register(SupportActionLog)
class SupportActionLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'support_operator', 'action_type', 'order', 'previous_status', 'new_status', 'created_at')
    list_filter = ('action_type',)
