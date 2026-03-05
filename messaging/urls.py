from django.urls import path
from . import webhooks, views, sync

app_name = 'messaging'

urlpatterns = [
    # Webhook endpoints
    path('webhooks/instagram/', webhooks.instagram_webhook, name='instagram-webhook'),
    path('webhooks/messenger/', webhooks.messenger_webhook, name='messenger-webhook'),
    
    # API endpoints for fetching data
    path('conversations/', views.get_conversations, name='get-conversations'),
    path('conversations/<int:conversation_id>/messages/', views.get_messages, name='get-messages'),
    path('conversations/<int:conversation_id>/send/', views.send_message, name='send-message'),
    
    # Sync conversations from Graph API
    path('sync/', sync.sync_conversations, name='sync-conversations'),
    
    # Analytics
    path('stats/', views.get_messaging_stats, name='get-messaging-stats'),
    
    # ============ AI Draft Management ============
    # List all pending drafts (or filter by status)
    path('drafts/', views.get_pending_drafts, name='get-pending-drafts'),
    
    # Get specific draft with full details
    path('drafts/<int:draft_id>/', views.get_draft, name='get-draft'),
    
    # Approve and send a draft
    path('drafts/<int:draft_id>/approve/', views.approve_draft, name='approve-draft'),
    
    # Reject a draft
    path('drafts/<int:draft_id>/reject/', views.reject_draft, name='reject-draft'),
    
    # Get detailed debug info for a draft
    path('drafts/<int:draft_id>/debug/', views.get_draft_debug, name='draft-debug'),
    
    # Get draft statistics
    path('drafts/stats/', views.get_draft_stats, name='draft-stats'),
]

