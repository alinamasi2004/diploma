from celery import shared_task

from apps.notifications.services import notify_support_role

from .models import EmergencyIncident


@shared_task
def notify_support_about_emergency(incident_id: int):
    try:
        incident = EmergencyIncident.objects.get(pk=incident_id)
    except EmergencyIncident.DoesNotExist:
        return 0
    return notify_support_role(
        type_='emergency',
        title=f'Emergency on order #{incident.order_id}',
        body=incident.reason[:200],
        payload={'incident_id': incident.id, 'order_id': incident.order_id},
    )
