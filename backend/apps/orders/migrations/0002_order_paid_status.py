from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='paid_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='order',
            name='status',
            field=models.CharField(
                choices=[
                    ('created', 'Created'),
                    ('payment_pending', 'Payment pending'),
                    ('published', 'Published'),
                    ('assigned', 'Assigned'),
                    ('paid', 'Paid'),
                    ('in_progress', 'In progress'),
                    ('work_marked_done', 'Work marked done'),
                    ('confirmed', 'Confirmed'),
                    ('dispute_opened', 'Dispute opened'),
                    ('emergency_flagged', 'Emergency flagged'),
                    ('resolved_paid', 'Resolved — paid to master'),
                    ('resolved_partial', 'Resolved — partial refund'),
                    ('resolved_refund', 'Resolved — full refund'),
                    ('cancelled', 'Cancelled'),
                    ('blocked', 'Blocked'),
                ],
                db_index=True,
                default='created',
                max_length=20,
            ),
        ),
    ]
