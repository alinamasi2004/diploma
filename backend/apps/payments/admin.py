from django.contrib import admin

from .models import Payment, Payout


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'customer', 'amount', 'status', 'provider', 'created_at')
    list_filter = ('status',)


@admin.register(Payout)
class PayoutAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'master', 'amount', 'status', 'scheduled_at', 'paid_at')
    list_filter = ('status',)
