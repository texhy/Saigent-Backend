from django.contrib import admin
from .models import Conversation, Message, WebhookEvent


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    """Admin interface for Conversation"""
    
    list_display = ['id', 'participant_name', 'account', 'last_message_at', 'unread_count', 'status']
    list_filter = ['status', 'account__platform', 'created_at']
    search_fields = ['participant_name', 'participant_username', 'platform_conv_id']
    readonly_fields = ['created_at', 'updated_at', 'platform_conv_id']
    
    fieldsets = (
        ('Conversation Details', {
            'fields': ('account', 'platform_conv_id', 'status')
        }),
        ('Participant Information', {
            'fields': ('participant_id', 'participant_name', 'participant_username')
        }),
        ('Statistics', {
            'fields': ('last_message_at', 'unread_count')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    """Admin interface for Message"""
    
    list_display = ['id', 'conversation', 'sender_name', 'direction', 'is_ai_generated', 'created_at']
    list_filter = ['direction', 'is_ai_generated', 'ai_intent', 'created_at']
    search_fields = ['content', 'sender_name', 'platform_msg_id']
    readonly_fields = ['created_at', 'platform_msg_id', 'raw_data']
    
    fieldsets = (
        ('Message Details', {
            'fields': ('conversation', 'platform_msg_id', 'direction', 'content')
        }),
        ('Sender Information', {
            'fields': ('sender_id', 'sender_name')
        }),
        ('AI Information', {
            'fields': ('is_ai_generated', 'ai_intent', 'ai_confidence', 'ai_latency_ms', 'rag_sources_used'),
            'classes': ('collapse',)
        }),
        ('Raw Data', {
            'fields': ('raw_data',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    """Admin interface for WebhookEvent"""
    
    list_display = ['id', 'platform', 'event_type', 'processed', 'created_at']
    list_filter = ['platform', 'processed', 'event_type', 'created_at']
    search_fields = ['event_type', 'error_message']
    readonly_fields = ['created_at', 'raw_payload']
    
    fieldsets = (
        ('Event Information', {
            'fields': ('platform', 'event_type', 'processed', 'processed_at')
        }),
        ('Payload', {
            'fields': ('raw_payload',),
            'classes': ('collapse',)
        }),
        ('Error Information', {
            'fields': ('error_message',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
