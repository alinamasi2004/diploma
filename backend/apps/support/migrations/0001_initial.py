import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('orders', '0001_initial'),
        ('disputes', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='EmergencyIncident',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reason', models.TextField()),
                ('status', models.CharField(
                    choices=[('open', 'Open'), ('in_review', 'In review'), ('resolved', 'Resolved'), ('rejected', 'Rejected')],
                    default='open', max_length=16,
                )),
                ('priority', models.CharField(
                    choices=[('normal', 'Normal'), ('high', 'High'), ('critical', 'Critical')],
                    default='high', max_length=10,
                )),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('handled_at', models.DateTimeField(blank=True, null=True)),
                ('created_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='incidents_created', to=settings.AUTH_USER_MODEL)),
                ('customer', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='incidents_as_customer', to=settings.AUTH_USER_MODEL)),
                ('master', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='incidents_as_master', to=settings.AUTH_USER_MODEL)),
                ('order', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='incidents', to='orders.order')),
                ('support_operator', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='incidents_handled', to=settings.AUTH_USER_MODEL)),
            ],
            options={'db_table': 'emergency_incidents', 'ordering': ['-created_at']},
        ),
        migrations.AddIndex(
            model_name='emergencyincident',
            index=models.Index(fields=['status', 'priority'], name='incidents_status_pri_idx'),
        ),
        migrations.CreateModel(
            name='SupportActionLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action_type', models.CharField(
                    choices=[
                        ('full_refund', 'Full refund'), ('partial_refund', 'Partial refund'),
                        ('pay_master', 'Pay master'), ('block_master', 'Block master'),
                        ('block_customer', 'Block customer'), ('unblock_user', 'Unblock user'),
                        ('close_incident', 'Close incident'), ('force_close_order', 'Force close order'),
                    ],
                    max_length=24,
                )),
                ('comment', models.TextField(blank=True, default='')),
                ('previous_status', models.CharField(blank=True, default='', max_length=32)),
                ('new_status', models.CharField(blank=True, default='', max_length=32)),
                ('metadata', models.JSONField(blank=True, default=dict)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('dispute', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='support_actions', to='disputes.dispute')),
                ('incident', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='actions', to='support.emergencyincident')),
                ('order', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='support_actions', to='orders.order')),
                ('support_operator', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='support_actions', to=settings.AUTH_USER_MODEL)),
            ],
            options={'db_table': 'support_action_log', 'ordering': ['-created_at']},
        ),
        migrations.AddIndex(
            model_name='supportactionlog',
            index=models.Index(fields=['support_operator', 'created_at'], name='sal_operator_idx'),
        ),
        migrations.AddIndex(
            model_name='supportactionlog',
            index=models.Index(fields=['action_type'], name='sal_action_idx'),
        ),
    ]
