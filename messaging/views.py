from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.db.models import Count, Avg, Q
from .models import Conversation, Message, AIResponseDraft
from .serializers import (
    ConversationSerializer, 
    MessageSerializer,
    AIResponseDraftSerializer,
    AIResponseDraftListSerializer
)
from connectors.models import ConnectedAccount
from connectors.services.instagram_service import InstagramService
from connectors.services.messenger_service import MessengerService
from datetime import timedelta
import time
import logging

logger = logging.getLogger(__name__)


@api_view(['GET'])
def get_conversations(request):
    """Get all conversations for connected accounts in current session.
    
    Query Parameters:
        account_id: Filter by specific account ID
        platform: Filter by platform ('instagram' or 'messenger')
        since: ISO timestamp - only return conversations updated after this time (for polling)
        limit: Maximum number of conversations to return (default: 50)
    
    Returns:
        conversations: List of conversation objects
        count: Number of conversations returned
        server_time: Current server time (use for next poll's 'since' parameter)
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get filter parameters
    account_id = request.GET.get('account_id')
    platform = request.GET.get('platform')
    since = request.GET.get('since')  # ISO timestamp for polling
    limit = int(request.GET.get('limit', 50))
    
    # Get connected accounts for this session
    accounts = ConnectedAccount.objects.filter(
        session_id=session_id,
        status='active'
    )
    
    # Apply filters if provided
    if account_id:
        accounts = accounts.filter(id=account_id)
    if platform:
        accounts = accounts.filter(platform=platform)
    
    # Get conversations for these accounts
    conversations = Conversation.objects.filter(
        account__in=accounts,
        status='active'
    ).select_related('account')
    
    # Filter by since timestamp for efficient polling
    if since:
        since_dt = parse_datetime(since)
        if since_dt:
            conversations = conversations.filter(updated_at__gt=since_dt)
            logger.debug(f"Polling conversations since {since_dt}")
    
    conversations = conversations.order_by('-last_message_at')[:limit]
    
    serializer = ConversationSerializer(conversations, many=True)
    
    # Get total unread count
    total_unread = Conversation.objects.filter(
        account__in=accounts,
        status='active',
        unread_count__gt=0
    ).aggregate(total=Count('id'))['total'] or 0
    
    logger.info(f"Retrieved {len(conversations)} conversations for session {session_id}")
    return Response({
        "conversations": serializer.data,
        "count": len(conversations),
        "total_unread": total_unread,
        "server_time": timezone.now().isoformat()  # For next poll
    })


@api_view(['GET'])
def get_messages(request, conversation_id):
    """Get messages for a specific conversation.
    
    Query Parameters:
        limit: Maximum number of messages to return (default: 50)
        since: ISO timestamp - only return messages created after this time (for polling)
        before: ISO timestamp - only return messages created before this time (for pagination)
    
    Returns:
        conversation: Conversation object
        messages: List of message objects (sorted oldest to newest for chat display)
        count: Number of messages returned
        has_more: Whether there are more messages available
        server_time: Current server time (use for next poll's 'since' parameter)
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Verify conversation belongs to user's session
    try:
        conversation = Conversation.objects.select_related('account').get(
            id=conversation_id,
            account__session_id=session_id
        )
    except Conversation.DoesNotExist:
        logger.warning(f"Conversation {conversation_id} not found for session {session_id}")
        return Response({"error": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND)
    
    # Get query parameters
    limit = int(request.GET.get('limit', 50))
    since = request.GET.get('since')  # For polling new messages
    before = request.GET.get('before')  # For loading older messages
    
    # Build query
    messages = conversation.messages.all()
    
    # Filter by since timestamp for polling
    if since:
        since_dt = parse_datetime(since)
        if since_dt:
            messages = messages.filter(created_at__gt=since_dt)
            logger.debug(f"Polling messages since {since_dt}")
    
    # Filter by before timestamp for pagination
    if before:
        before_dt = parse_datetime(before)
        if before_dt:
            messages = messages.filter(created_at__lt=before_dt)
    
    # Get total count before limiting
    total_count = messages.count()
    
    # Messages are ordered by -created_at in model, so we get newest first
    # But for chat display, we want oldest first, so we'll reverse after limiting
    messages_list = list(messages[:limit])
    
    # Reverse to get chronological order (oldest to newest) for chat display
    messages_list.reverse()
    
    serializer = MessageSerializer(messages_list, many=True, context={'request': request})
    
    # Mark messages as read only on full load (not polling)
    if not since and conversation.unread_count > 0:
        conversation.unread_count = 0
        conversation.save()
    
    logger.info(f"Retrieved {len(messages_list)} messages for conversation {conversation_id}")
    return Response({
        "conversation": ConversationSerializer(conversation).data,
        "messages": serializer.data,
        "count": len(messages_list),
        "has_more": total_count > limit,
        "server_time": timezone.now().isoformat()  # For next poll
    })


@api_view(['POST'])
def send_message(request, conversation_id):
    """Send a message in a conversation"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get message text
    text = request.data.get('text')
    if not text or not text.strip():
        return Response({"error": "Message text is required"}, status=status.HTTP_400_BAD_REQUEST)
    
    # Verify conversation belongs to user's session
    try:
        conversation = Conversation.objects.select_related('account').get(
            id=conversation_id,
            account__session_id=session_id
        )
    except Conversation.DoesNotExist:
        logger.warning(f"Conversation {conversation_id} not found for session {session_id}")
        return Response({"error": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND)
    
    account = conversation.account
    
    try:
        # Send message via appropriate service
        if account.platform == 'instagram':
            service = InstagramService()
            result = service.send_message(
                page_id=account.page_id,
                recipient_id=conversation.participant_id,
                text=text.strip(),
                page_token=account.get_access_token()
            )
        else:  # messenger
            service = MessengerService()
            result = service.send_message(
                page_token=account.get_access_token(),
                recipient_id=conversation.participant_id,
                text=text.strip()
            )
        
        # Check for errors
        if 'error' in result:
            error_msg = result.get('error', {}).get('message', 'Unknown error')
            logger.error(f"Failed to send message: {error_msg}")
            return Response({
                "error": "Failed to send message",
                "details": error_msg
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Save message to database
        message = Message.objects.create(
            conversation=conversation,
            platform_msg_id=result.get('message_id', f"manual_{conversation.id}"),
            direction='outbound',
            content=text.strip(),
            sender_id=account.page_id,
            sender_name=account.page_name,
            is_ai_generated=False,
            raw_data=result
        )
        
        # Update conversation
        conversation.last_message_at = message.created_at
        conversation.save()
        
        logger.info(f"Message sent successfully in conversation {conversation_id}")
        return Response({
            "message": MessageSerializer(message, context={'request': request}).data,
            "status": "sent"
        })
        
    except Exception as e:
        logger.error(f"Error sending message: {e}", exc_info=True)
        return Response({
            "error": "Failed to send message",
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_messaging_stats(request):
    """Get messaging statistics for dashboard analytics.
    
    Returns comprehensive stats about conversations and messages
    for all connected accounts in the current session.
    
    Returns:
        conversations: Stats about conversations (total, active, unread, by_platform)
        messages: Stats about messages (total, today, by_platform with breakdowns)
        ai_performance: AI response metrics (avg latency, total responses)
        channels: Per-channel breakdown with detailed stats
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    try:
        # Get connected accounts for this session
        accounts = ConnectedAccount.objects.filter(
            session_id=session_id,
            status='active'
        )
        
        if not accounts.exists():
            return Response({
                "conversations": {"total": 0, "active": 0, "unread": 0, "by_platform": {}},
                "messages": {"total": 0, "today": 0, "by_platform": {}},
                "ai_performance": {"avg_latency_ms": 0, "total_ai_responses": 0},
                "channels": []
            })
        
        # Get all conversations for these accounts
        conversations = Conversation.objects.filter(account__in=accounts)
        
        # Conversations stats by platform
        conv_by_platform = conversations.values('account__platform').annotate(
            count=Count('id'),
            unread=Count('id', filter=Q(unread_count__gt=0))
        )
        
        # Active conversations (with messages in last 24 hours)
        last_24h = timezone.now() - timedelta(hours=24)
        active_conversations = conversations.filter(last_message_at__gte=last_24h).count()
        
        # Total unread conversations
        total_unread = conversations.filter(unread_count__gt=0).count()
        
        # Get all messages for these accounts
        messages = Message.objects.filter(conversation__account__in=accounts)
        
        # Messages stats by platform
        msg_by_platform = messages.values('conversation__account__platform').annotate(
            total=Count('id'),
            inbound=Count('id', filter=Q(direction='inbound')),
            outbound=Count('id', filter=Q(direction='outbound')),
            ai_generated=Count('id', filter=Q(is_ai_generated=True)),
            human_sent=Count('id', filter=Q(direction='outbound', is_ai_generated=False))
        )
        
        # Messages today
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        messages_today = messages.filter(created_at__gte=today_start).count()
        
        # AI performance metrics
        ai_messages = messages.filter(is_ai_generated=True, ai_latency_ms__isnull=False)
        ai_stats = ai_messages.aggregate(
            avg_latency=Avg('ai_latency_ms'),
            total_count=Count('id')
        )
        
        # Build platform breakdown dictionaries
        conv_platform_dict = {
            item['account__platform']: {
                'total': item['count'],
                'unread': item['unread']
            }
            for item in conv_by_platform
        }
        
        msg_platform_dict = {
            item['conversation__account__platform']: {
                'total': item['total'],
                'inbound': item['inbound'],
                'outbound': item['outbound'],
                'ai_generated': item['ai_generated'],
                'human_sent': item['human_sent']
            }
            for item in msg_by_platform
        }
        
        # Build per-channel stats
        channels = []
        for account in accounts:
            account_convs = conversations.filter(account=account)
            account_msgs = messages.filter(conversation__account=account)
            
            channels.append({
                'account_id': account.id,
                'platform': account.platform,
                'page_name': account.page_name,
                'instagram_username': account.instagram_username,
                'conversations': account_convs.count(),
                'unread': account_convs.filter(unread_count__gt=0).count(),
                'messages_total': account_msgs.count(),
                'messages_today': account_msgs.filter(created_at__gte=today_start).count(),
                'ai_responses': account_msgs.filter(is_ai_generated=True).count()
            })
        
        return Response({
            "conversations": {
                "total": conversations.count(),
                "active": active_conversations,
                "unread": total_unread,
                "by_platform": conv_platform_dict
            },
            "messages": {
                "total": messages.count(),
                "today": messages_today,
                "by_platform": msg_platform_dict
            },
            "ai_performance": {
                "avg_latency_ms": round(ai_stats['avg_latency'] or 0, 2),
                "total_ai_responses": ai_stats['total_count'] or 0
            },
            "channels": channels
        })
        
    except Exception as e:
        logger.error(f"❌ Error getting messaging stats: {e}", exc_info=True)
        return Response({
            "error": "Failed to get statistics",
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ============ AI Draft Management API ============

@api_view(['GET'])
def get_pending_drafts(request):
    """
    Get all pending AI drafts for review.
    
    Query Parameters:
        status: Filter by status ('pending', 'approved', 'rejected', 'edited', 'expired', 'all')
                Default: 'pending'
        limit: Maximum number of drafts to return (default: 50)
        since: ISO timestamp - only return drafts created after this time (for polling)
    
    Returns:
        drafts: List of draft objects
        count: Number of drafts returned
        total_pending: Total number of pending drafts
        server_time: Current server time
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get filter parameters
    status_filter = request.GET.get('status', 'pending')
    limit = int(request.GET.get('limit', 50))
    since = request.GET.get('since')
    
    # Base query - filter by session
    drafts = AIResponseDraft.objects.filter(
        conversation__account__session_id=session_id
    ).select_related(
        'conversation',
        'conversation__account',
        'inbound_message'
    )
    
    # Apply status filter
    if status_filter != 'all':
        drafts = drafts.filter(status=status_filter)
    
    # Apply since filter for polling
    if since:
        since_dt = parse_datetime(since)
        if since_dt:
            drafts = drafts.filter(created_at__gt=since_dt)
    
    # Order by creation time (newest first)
    drafts = drafts.order_by('-created_at')[:limit]
    
    # Use lightweight serializer for list view
    serializer = AIResponseDraftListSerializer(drafts, many=True, context={'request': request})
    
    # Get total pending count
    total_pending = AIResponseDraft.objects.filter(
        conversation__account__session_id=session_id,
        status='pending'
    ).count()
    
    logger.info(f"📋 Retrieved {len(drafts)} drafts for session {session_id} (pending: {total_pending})")
    
    return Response({
        "drafts": serializer.data,
        "count": len(drafts),
        "total_pending": total_pending,
        "server_time": timezone.now().isoformat()
    })


@api_view(['GET'])
def get_draft(request, draft_id):
    """
    Get a specific draft with full details including debug logs.
    
    Returns complete draft information including:
    - Full inbound message
    - Complete retrieval metrics
    - All RAG sources
    - Debug timeline
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    draft = get_object_or_404(
        AIResponseDraft.objects.select_related(
            'conversation',
            'conversation__account',
            'inbound_message',
            'sent_message'
        ),
        id=draft_id,
        conversation__account__session_id=session_id
    )
    
    serializer = AIResponseDraftSerializer(draft, context={'request': request})
    
    return Response({
        "draft": serializer.data
    })


@api_view(['POST'])
def approve_draft(request, draft_id):
    """
    Approve and send an AI draft.
    
    Request Body (optional):
        edited_content: Modified content to send instead of original draft
    
    Returns:
        status: 'sent'
        message: The sent message object
        draft: Updated draft object
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get optional edited content
    edited_content = request.data.get('edited_content')
    
    # Find the draft
    draft = get_object_or_404(
        AIResponseDraft.objects.select_related(
            'conversation',
            'conversation__account'
        ),
        id=draft_id,
        conversation__account__session_id=session_id
    )
    
    # Check if draft can be approved
    if draft.status not in ['pending']:
        return Response({
            "error": f"Draft cannot be approved (current status: {draft.status})"
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Use edited content if provided, otherwise use original draft
    content_to_send = edited_content.strip() if edited_content else draft.draft_content
    
    account = draft.conversation.account
    conversation = draft.conversation
    
    logger.info(f"📤 Approving draft {draft_id} for {account.platform}")
    
    try:
        # Send message via appropriate service
        if account.platform == 'instagram':
            service = InstagramService()
            result = service.send_message(
                page_id=account.page_id,
                recipient_id=conversation.participant_id,
                text=content_to_send,
                page_token=account.get_access_token()
            )
        else:  # messenger
            service = MessengerService()
            result = service.send_message(
                page_token=account.get_access_token(),
                recipient_id=conversation.participant_id,
                text=content_to_send
            )
        
        # Check for errors
        if 'error' in result:
            error_msg = result.get('error', {}).get('message', 'Unknown error')
            logger.error(f"❌ Failed to send draft: {error_msg}")
            return Response({
                "error": "Failed to send message",
                "details": error_msg
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Create sent message record
        sent_message = Message.objects.create(
            conversation=conversation,
            platform_msg_id=result.get('message_id', f"draft_{draft_id}_{int(time.time())}"),
            direction='outbound',
            content=content_to_send,
            sender_id=account.page_id,
            sender_name=account.page_name,
            is_ai_generated=True,
            ai_intent=draft.detected_intent,
            ai_confidence=draft.response_confidence,
            ai_latency_ms=draft.total_latency_ms,
            rag_sources_used=draft.rag_sources,
            raw_data=result
        )
        
        # Update draft status
        draft.status = 'edited' if edited_content else 'approved'
        draft.edited_content = edited_content
        draft.sent_message = sent_message
        draft.reviewed_at = timezone.now()
        draft.reviewed_by = session_id
        draft.save()
        
        # Update conversation
        conversation.last_message_at = sent_message.created_at
        conversation.save()
        
        logger.info(f"✅ Draft {draft_id} approved and sent as message {sent_message.id}")
        
        return Response({
            "status": "sent",
            "message": MessageSerializer(sent_message, context={'request': request}).data,
            "draft": AIResponseDraftListSerializer(draft, context={'request': request}).data
        })
        
    except Exception as e:
        logger.error(f"❌ Error approving draft: {e}", exc_info=True)
        return Response({
            "error": "Failed to send message",
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def reject_draft(request, draft_id):
    """
    Reject an AI draft.
    
    Request Body (optional):
        reason: Reason for rejection (for analytics)
    
    Returns:
        status: 'rejected'
        draft: Updated draft object
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get optional rejection reason
    reason = request.data.get('reason', '')
    
    # Find the draft
    draft = get_object_or_404(
        AIResponseDraft,
        id=draft_id,
        conversation__account__session_id=session_id
    )
    
    # Check if draft can be rejected
    if draft.status not in ['pending']:
        return Response({
            "error": f"Draft cannot be rejected (current status: {draft.status})"
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Update draft status
    draft.status = 'rejected'
    draft.reviewed_at = timezone.now()
    draft.reviewed_by = session_id
    
    # Store rejection reason in debug logs if provided
    if reason:
        draft.debug_logs = draft.debug_logs + [{
            'step': 'rejected',
            'timestamp': timezone.now().isoformat(),
            'details': {'reason': reason}
        }]
    
    draft.save()
    
    logger.info(f"❌ Draft {draft_id} rejected by session {session_id}")
    
    return Response({
        "status": "rejected",
        "draft": AIResponseDraftListSerializer(draft, context={'request': request}).data
    })


@api_view(['GET'])
def get_draft_debug(request, draft_id):
    """
    Get detailed debug information for a draft.
    
    Returns comprehensive debugging data including:
    - Step-by-step timeline
    - RAG retrieval metrics (MRR, NDCG, scores)
    - All sources with content previews
    - LLM generation details
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    draft = get_object_or_404(
        AIResponseDraft,
        id=draft_id,
        conversation__account__session_id=session_id
    )
    
    return Response({
        "draft_id": draft.id,
        "status": draft.status,
        
        # Timing
        "timing": {
            "generation_time_ms": draft.generation_time_ms,
            "total_latency_ms": draft.total_latency_ms,
            "retrieval_time_ms": draft.retrieval_metrics.get('retrieval_time_ms', 0) if draft.retrieval_metrics else 0,
        },
        
        # RAG metrics
        "retrieval_metrics": draft.retrieval_metrics,
        
        # Sources used
        "rag_sources": draft.rag_sources,
        "rag_chunks_retrieved": draft.rag_chunks_retrieved,
        "rag_query": draft.rag_query,
        
        # Intent detection
        "intent": {
            "detected": draft.detected_intent,
            "confidence": draft.intent_confidence,
        },
        
        # Response confidence
        "response_confidence": draft.response_confidence,
        
        # Model info
        "model": {
            "name": draft.model_name,
            "generation_time_ms": draft.generation_time_ms,
        },
        
        # Debug timeline
        "debug_logs": draft.debug_logs,
        
        # Review info
        "review": {
            "status": draft.status,
            "reviewed_at": draft.reviewed_at.isoformat() if draft.reviewed_at else None,
            "reviewed_by": draft.reviewed_by,
        }
    })


@api_view(['GET'])
def get_draft_stats(request):
    """
    Get statistics about AI drafts for the current session.
    
    Returns:
        - Total drafts by status
        - Average confidence scores
        - Average latency
        - RAG quality metrics
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    drafts = AIResponseDraft.objects.filter(
        conversation__account__session_id=session_id
    )
    
    # Count by status
    status_counts = drafts.values('status').annotate(count=Count('id'))
    status_dict = {item['status']: item['count'] for item in status_counts}
    
    # Aggregate metrics
    metrics = drafts.aggregate(
        avg_confidence=Avg('response_confidence'),
        avg_intent_confidence=Avg('intent_confidence'),
        avg_generation_time=Avg('generation_time_ms'),
        avg_total_latency=Avg('total_latency_ms'),
        total_count=Count('id')
    )
    
    # Calculate approval rate
    total_reviewed = status_dict.get('approved', 0) + status_dict.get('edited', 0) + status_dict.get('rejected', 0)
    approved_count = status_dict.get('approved', 0) + status_dict.get('edited', 0)
    approval_rate = (approved_count / total_reviewed * 100) if total_reviewed > 0 else 0
    
    # Calculate edit rate
    edit_rate = (status_dict.get('edited', 0) / approved_count * 100) if approved_count > 0 else 0
    
    return Response({
        "by_status": {
            "pending": status_dict.get('pending', 0),
            "approved": status_dict.get('approved', 0),
            "rejected": status_dict.get('rejected', 0),
            "edited": status_dict.get('edited', 0),
            "expired": status_dict.get('expired', 0),
            "auto_sent": status_dict.get('auto_sent', 0),
        },
        "totals": {
            "total": metrics['total_count'] or 0,
            "reviewed": total_reviewed,
        },
        "rates": {
            "approval_rate": round(approval_rate, 1),
            "edit_rate": round(edit_rate, 1),
        },
        "averages": {
            "confidence": round(metrics['avg_confidence'] or 0, 3),
            "intent_confidence": round(metrics['avg_intent_confidence'] or 0, 3),
            "generation_time_ms": round(metrics['avg_generation_time'] or 0, 0),
            "total_latency_ms": round(metrics['avg_total_latency'] or 0, 0),
        }
    })
