from django.contrib import admin
from .models import Business


@admin.register(Business)
class BusinessAdmin(admin.ModelAdmin):
    list_display = ('business_name', 'email', 'business_type', 'is_active', 'created_at')
    list_filter = ('business_type', 'is_active')
    search_fields = ('business_name', 'email')
    readonly_fields = ('session_id', 'password', 'created_at', 'updated_at')
    ordering = ('-created_at',)
