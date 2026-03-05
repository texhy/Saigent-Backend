from django.contrib import admin
from .models import KnowledgeBase, KnowledgeChunk


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    """Admin interface for KnowledgeBase"""
    
    list_display = ['id', 'source_title', 'source_type', 'status', 'total_chunks', 'created_at']
    list_filter = ['source_type', 'status', 'created_at']
    search_fields = ['source_title', 'source_url', 'session_id']
    readonly_fields = ['created_at', 'total_chunks']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('session_id', 'source_type', 'source_title', 'status')
        }),
        ('Source Details', {
            'fields': ('source_url',)
        }),
        ('Statistics', {
            'fields': ('total_chunks', 'error_message')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


@admin.register(KnowledgeChunk)
class KnowledgeChunkAdmin(admin.ModelAdmin):
    """Admin interface for KnowledgeChunk"""
    
    list_display = ['id', 'knowledge_base', 'chunk_index', 'created_at']
    list_filter = ['knowledge_base__source_type', 'created_at']
    search_fields = ['content', 'knowledge_base__source_title']
    readonly_fields = ['created_at', 'embedding']
    
    fieldsets = (
        ('Chunk Information', {
            'fields': ('knowledge_base', 'chunk_index', 'content')
        }),
        ('Metadata', {
            'fields': ('metadata',),
            'classes': ('collapse',)
        }),
        ('Vector Data', {
            'fields': ('embedding', 'content_tsv'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
