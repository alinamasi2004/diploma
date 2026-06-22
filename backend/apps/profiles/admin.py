from django.contrib.gis import admin as gis_admin
from django.contrib import admin

from .models import Profile, MasterProfile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'first_name', 'last_name', 'rating', 'reviews_count')


@admin.register(MasterProfile)
class MasterProfileAdmin(gis_admin.GISModelAdmin):
    list_display = ('user', 'work_radius_km', 'is_verified', 'is_available', 'completed_orders_count')
    list_filter = ('is_verified', 'is_available')
