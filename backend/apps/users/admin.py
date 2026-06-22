from django.contrib import admin

from .models import User, OTPCode


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('phone', 'role', 'is_phone_verified', 'is_blocked', 'is_active', 'created_at')
    list_filter = ('role', 'is_phone_verified', 'is_blocked', 'is_active')
    search_fields = ('phone',)


@admin.register(OTPCode)
class OTPCodeAdmin(admin.ModelAdmin):
    list_display = ('phone', 'code', 'is_used', 'created_at', 'expires_at')
    list_filter = ('is_used',)
    search_fields = ('phone',)
