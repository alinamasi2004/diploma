from django.contrib.gis import admin as gis_admin
from django.contrib import admin

from .models import Order


@admin.register(Order)
class OrderAdmin(gis_admin.GISModelAdmin):
    list_display = ('id', 'customer', 'master', 'category', 'status', 'price', 'created_at')
    list_filter = ('status', 'category')
    search_fields = ('title', 'customer__phone', 'master__phone')
    readonly_fields = ('created_at', 'updated_at')
