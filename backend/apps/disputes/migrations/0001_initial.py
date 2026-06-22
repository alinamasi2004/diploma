import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('orders', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Dispute',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reason', models.TextField()),
                ('comment', models.TextField(blank=True, default='')),
                ('status', models.CharField(
                    choices=[('opened', 'Opened'), ('voting', 'Voting'), ('resolved', 'Resolved'), ('cancelled', 'Cancelled')],
                    default='opened', max_length=16,
                )),
                ('resolution', models.CharField(
                    blank=True, null=True, max_length=20,
                    choices=[('pay_master', 'Pay master'), ('partial_refund', 'Partial refund'), ('full_refund', 'Full refund')],
                )),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('resolved_at', models.DateTimeField(blank=True, null=True)),
                ('opened_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='disputes_opened', to=settings.AUTH_USER_MODEL)),
                ('order', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='dispute', to='orders.order')),
            ],
            options={'db_table': 'disputes'},
        ),
        migrations.CreateModel(
            name='DisputeJudge',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('vote', models.CharField(
                    blank=True, null=True, max_length=20,
                    choices=[('pay_master', 'Pay master'), ('partial_refund', 'Partial refund'), ('full_refund', 'Full refund')],
                )),
                ('comment', models.TextField(blank=True, default='')),
                ('assigned_at', models.DateTimeField(auto_now_add=True)),
                ('voted_at', models.DateTimeField(blank=True, null=True)),
                ('dispute', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='judges', to='disputes.dispute')),
                ('master', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='judge_assignments', to=settings.AUTH_USER_MODEL)),
            ],
            options={'db_table': 'dispute_judges'},
        ),
        migrations.AddConstraint(
            model_name='disputejudge',
            constraint=models.UniqueConstraint(fields=('dispute', 'master'), name='unique_judge_per_dispute'),
        ),
    ]
