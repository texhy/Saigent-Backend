from django.contrib import admin
from .models import ConnectedAccount


@admin.register(ConnectedAccount)
class ConnectedAccountAdmin(admin.ModelAdmin):
    """Admin interface for ConnectedAccount"""
    
    list_display = ['id', 'platform', 'page_name', 'instagram_username', 'status', 'created_at']
    list_filter = ['platform', 'status', 'created_at']
    search_fields = ['page_name', 'instagram_username', 'page_id', 'session_id']
    readonly_fields = ['created_at', 'updated_at', 'access_token_encrypted']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('session_id', 'platform', 'status')
        }),
        ('Page Information', {
            'fields': ('page_id', 'page_name')
        }),
        ('Instagram Information', {
            'fields': ('instagram_id', 'instagram_username'),
            'classes': ('collapse',)
        }),
        ('Token Information', {
            'fields': ('access_token_encrypted', 'token_expires_at'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
