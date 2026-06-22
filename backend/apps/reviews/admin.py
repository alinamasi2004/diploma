from django.contrib import admin

from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'author', 'target', 'rating', 'is_published', 'created_at')
    list_filter = ('is_published', 'rating')
