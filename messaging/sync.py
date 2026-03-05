"""
Sync conversations and messages from Meta Graph API to local database.
This module fetches existing conversations that aren't captured by webhooks.
"""

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from connectors.models import ConnectedAccount
from connectors.services.instagram_service import InstagramService
from connectors.services.messenger_service import MessengerService
from .models import Conversation, Message
from .serializers import ConversationSerializer
import logging
import requests

logger = logging.getLogger(__name__)

GRAPH_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"


@api_view(['POST'])
def sync_conversations(request):
    """
    Sync conversations from Meta Graph API to local database.
    
    This fetches existing conversations and messages that weren't captured
    by webhooks (e.g., conversations that existed before connecting the account).
    
    Query Parameters:
        account_id: Optional - sync only this specific account
        platform: Optional - sync only accounts of this platform ('instagram' or 'messenger')
    
    Returns:
        synced_accounts: Number of accounts synced
        synced_conversations: Total conversations synced
        synced_messages: Total messages synced
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get filter parameters
    account_id = request.GET.get('account_id') or request.data.get('account_id')
    platform = request.GET.get('platform') or request.data.get('platform')
    
    # Get connected accounts for this session
    accounts = ConnectedAccount.objects.filter(
        session_id=session_id,
        status='active'
    )
    
    if account_id:
        accounts = accounts.filter(id=account_id)
    if platform:
        accounts = accounts.filter(platform=platform)
    
    if not accounts.exists():
        return Response({
            "error": "No connected accounts found",
            "synced_accounts": 0
        }, status=status.HTTP_404_NOT_FOUND)
    
    total_conversations = 0
    total_messages = 0
    synced_accounts = 0
    errors = []
    
    for account in accounts:
        try:
            if account.platform == 'instagram':
                convs, msgs = sync_instagram_conversations(account)
            else:  # messenger
                convs, msgs = sync_messenger_conversations(account)
            
            total_conversations += convs
            total_messages += msgs
            synced_accounts += 1
            
            logger.info(f"✅ Synced {convs} conversations, {msgs} messages for {account.platform} account {account.page_name}")
            
        except Exception as e:
            logger.error(f"❌ Failed to sync {account.platform} account {account.page_name}: {e}", exc_info=True)
            errors.append({
                "account_id": account.id,
                "platform": account.platform,
                "error": str(e)
            })
    
    return Response({
        "synced_accounts": synced_accounts,
        "synced_conversations": total_conversations,
        "synced_messages": total_messages,
        "errors": errors if errors else None
    })


def sync_instagram_conversations(account):
    """
    Sync Instagram conversations for a connected account.
    
    Uses the Page ID with platform=instagram filter to get Instagram DM conversations.
    """
    page_token = account.get_access_token()
    page_id = account.page_id
    
    logger.info(f"🔄 Syncing Instagram conversations for page {page_id} ({account.page_name})")
    
    # Fetch conversations from Graph API
    # Instagram uses the Page's conversations endpoint with platform=instagram
    conv_response = requests.get(
        f"{GRAPH_BASE}/{page_id}/conversations",
        params={
            "access_token": page_token,
            "platform": "instagram",
            "limit": 50,
            "fields": "id,updated_time,participants{id,name,username}",
        },
        timeout=15,
    )
    
    if conv_response.status_code != 200:
        error_data = conv_response.json() if 'application/json' in conv_response.headers.get('content-type', '') else {"raw": conv_response.text}
        logger.error(f"Failed to fetch Instagram conversations: {error_data}")
        raise Exception(f"Graph API error: {error_data.get('error', {}).get('message', 'Unknown')}")
    
    conv_data = conv_response.json().get("data", [])
    logger.info(f"📬 Found {len(conv_data)} Instagram conversations")
    
    synced_convs = 0
    synced_msgs = 0
    
    for conv in conv_data:
        conv_id = conv.get("id")
        updated_time = conv.get("updated_time")
        
        # Parse participants - Instagram structure
        participants_data = conv.get("participants", {})
        if isinstance(participants_data, dict):
            participants = participants_data.get("data", [])
        else:
            participants = participants_data if isinstance(participants_data, list) else []
        
        # Find the other participant (not the Instagram account)
        other = None
        for p in participants:
            p_id = p.get("id")
            if p_id != account.instagram_id and p_id != page_id:
                other = p
                break
        
        if not other and participants:
            # Take first participant if no "other" found
            other = participants[0] if participants[0].get("id") != account.instagram_id else (participants[1] if len(participants) > 1 else participants[0])
        
        if not other:
            logger.warning(f"No participant found for conversation {conv_id}, skipping")
            continue
        
        participant_id = other.get("id", "unknown")
        participant_name = other.get("name") or other.get("username") or f"User {participant_id[:8]}"
        participant_username = other.get("username", "")
        
        # Create or update conversation in database
        conversation, created = Conversation.objects.update_or_create(
            platform_conv_id=conv_id,
            account=account,
            defaults={
                "participant_id": participant_id,
                "participant_name": participant_name,
                "participant_username": participant_username,
                "last_message_at": parse_datetime(updated_time) if updated_time else timezone.now(),
                "status": "active",
            }
        )
        
        if created:
            synced_convs += 1
            logger.debug(f"Created conversation with {participant_name}")
        
        # Fetch messages for this conversation
        msgs_synced = sync_conversation_messages(conversation, page_token, account.instagram_id or page_id)
        synced_msgs += msgs_synced
    
    return synced_convs, synced_msgs


def sync_messenger_conversations(account):
    """
    Sync Messenger conversations for a connected account.
    """
    page_token = account.get_access_token()
    page_id = account.page_id
    
    logger.info(f"🔄 Syncing Messenger conversations for page {page_id} ({account.page_name})")
    
    # Fetch conversations from Graph API (Messenger - no platform filter)
    conv_response = requests.get(
        f"{GRAPH_BASE}/{page_id}/conversations",
        params={
            "access_token": page_token,
            "limit": 50,
            "fields": "id,updated_time,participants",
        },
        timeout=15,
    )
    
    if conv_response.status_code != 200:
        error_data = conv_response.json() if 'application/json' in conv_response.headers.get('content-type', '') else {"raw": conv_response.text}
        logger.error(f"Failed to fetch Messenger conversations: {error_data}")
        raise Exception(f"Graph API error: {error_data.get('error', {}).get('message', 'Unknown')}")
    
    conv_data = conv_response.json().get("data", [])
    logger.info(f"📬 Found {len(conv_data)} Messenger conversations")
    
    synced_convs = 0
    synced_msgs = 0
    
    for conv in conv_data:
        conv_id = conv.get("id")
        updated_time = conv.get("updated_time")
        
        # Parse participants
        participants = conv.get("participants", {}).get("data", [])
        
        # Find the other participant (not the page)
        other = None
        for p in participants:
            if p.get("id") != page_id:
                other = p
                break
        
        if not other and participants:
            other = participants[0]
        
        if not other:
            logger.warning(f"No participant found for conversation {conv_id}, skipping")
            continue
        
        participant_id = other.get("id", "unknown")
        participant_name = other.get("name", f"User {participant_id[:8]}")
        
        # Create or update conversation in database
        conversation, created = Conversation.objects.update_or_create(
            platform_conv_id=conv_id,
            account=account,
            defaults={
                "participant_id": participant_id,
                "participant_name": participant_name,
                "last_message_at": parse_datetime(updated_time) if updated_time else timezone.now(),
                "status": "active",
            }
        )
        
        if created:
            synced_convs += 1
            logger.debug(f"Created conversation with {participant_name}")
        
        # Fetch messages for this conversation
        msgs_synced = sync_conversation_messages(conversation, page_token, page_id)
        synced_msgs += msgs_synced
    
    return synced_convs, synced_msgs


def sync_conversation_messages(conversation, page_token, my_id):
    """
    Sync messages for a specific conversation.
    
    Args:
        conversation: Conversation model instance
        page_token: Access token for Graph API
        my_id: The ID of the page/instagram account (to determine message direction)
    
    Returns:
        Number of messages synced
    """
    conv_id = conversation.platform_conv_id
    
    try:
        msg_response = requests.get(
            f"{GRAPH_BASE}/{conv_id}/messages",
            params={
                "access_token": page_token,
                "limit": 25,  # Get last 25 messages
                "fields": "id,message,from{id,name,username},created_time",
            },
            timeout=15,
        )
        
        if msg_response.status_code != 200:
            logger.warning(f"Failed to fetch messages for conversation {conv_id}")
            return 0
        
        messages_data = msg_response.json().get("data", [])
        synced_count = 0
        
        for msg in messages_data:
            msg_id = msg.get("id")
            message_text = msg.get("message", "")
            created_time = msg.get("created_time")
            
            # Skip empty messages (media-only, etc.)
            if not message_text or not message_text.strip():
                continue
            
            # Determine direction based on sender
            from_data = msg.get("from", {})
            from_id = from_data.get("id")
            from_name = from_data.get("name") or from_data.get("username") or "Unknown"
            
            # Message is outbound if from our page/instagram, inbound otherwise
            direction = "outbound" if from_id == my_id else "inbound"
            
            # Create message if doesn't exist
            message, created = Message.objects.get_or_create(
                platform_msg_id=msg_id,
                conversation=conversation,
                defaults={
                    "direction": direction,
                    "content": message_text.strip(),
                    "sender_id": from_id,
                    "sender_name": from_name,
                    "created_at": parse_datetime(created_time) if created_time else timezone.now(),
                    "raw_data": msg,
                }
            )
            
            if created:
                synced_count += 1
        
        # Update conversation's last message time if we synced messages
        if synced_count > 0:
            latest_msg = conversation.messages.order_by('-created_at').first()
            if latest_msg:
                conversation.last_message_at = latest_msg.created_at
                conversation.save()
        
        return synced_count
        
    except Exception as e:
        logger.error(f"Error syncing messages for conversation {conv_id}: {e}")
        return 0

