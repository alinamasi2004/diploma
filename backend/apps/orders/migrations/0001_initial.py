import django.contrib.gis.db.models.fields
import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('categories', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Order',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('title', models.CharField(max_length=200)),
                ('description', models.TextField()),
                ('address_full', models.CharField(max_length=500)),
                ('address_public_area', models.CharField(blank=True, default='', help_text='Public area like neighbourhood — shown before assignment.', max_length=200)),
                ('location', django.contrib.gis.db.models.fields.PointField(geography=True, srid=4326)),
                ('price', models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('status', models.CharField(
                    choices=[
                        ('created', 'Created'), ('payment_pending', 'Payment pending'),
                        ('published', 'Published'), ('assigned', 'Assigned'),
                        ('in_progress', 'In progress'), ('work_marked_done', 'Work marked done'),
                        ('confirmed', 'Confirmed'), ('dispute_opened', 'Dispute opened'),
                        ('emergency_flagged', 'Emergency flagged'),
                        ('resolved_paid', 'Resolved — paid to master'),
                        ('resolved_partial', 'Resolved — partial refund'),
                        ('resolved_refund', 'Resolved — full refund'),
                        ('cancelled', 'Cancelled'), ('blocked', 'Blocked'),
                    ],
                    db_index=True, default='created', max_length=20,
                )),
                ('assigned_at', models.DateTimeField(blank=True, null=True)),
                ('started_at', models.DateTimeField(blank=True, null=True)),
                ('done_marked_at', models.DateTimeField(blank=True, null=True)),
                ('can_confirm_after', models.DateTimeField(blank=True, null=True)),
                ('completed_at', models.DateTimeField(blank=True, null=True)),
                ('cancelled_at', models.DateTimeField(blank=True, null=True)),
                ('emergency_flagged_at', models.DateTimeField(blank=True, null=True)),
                ('dispute_opened_at', models.DateTimeField(blank=True, null=True)),
                ('category', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='orders', to='categories.servicecategory')),
                ('customer', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='customer_orders', to=settings.AUTH_USER_MODEL)),
                ('master', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='master_orders', to=settings.AUTH_USER_MODEL)),
            ],
            options={'db_table': 'orders', 'ordering': ['-created_at']},
        ),
        migrations.AddIndex(
            model_name='order',
            index=models.Index(fields=['status'], name='orders_status_idx'),
        ),
        migrations.AddIndex(
            model_name='order',
            index=models.Index(fields=['customer', 'status'], name='orders_customer_status_idx'),
        ),
        migrations.AddIndex(
            model_name='order',
            index=models.Index(fields=['master', 'status'], name='orders_master_status_idx'),
        ),
    ]
