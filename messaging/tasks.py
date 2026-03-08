from celery import shared_task
from datetime import timedelta
from django.db import models
from django.utils import timezone
from django.conf import settings
from .models import Conversation, Message, WebhookEvent, AIResponseDraft
from connectors.models import ConnectedAccount
import logging
import time
import os
import uuid
import requests as http_requests
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Configuration for draft vs auto-send behavior
AI_AUTO_SEND_ENABLED = getattr(settings, 'AI_AUTO_SEND_ENABLED',  True)  # Default: create drafts
AI_AUTO_SEND_CONFIDENCE_THRESHOLD = getattr(settings, 'AI_AUTO_SEND_CONFIDENCE_THRESHOLD', 0.70)  # Min confidence for auto-send

ATTACHMENT_EXTENSIONS = {
    'image': '.jpg',
    'sticker': '.png',
    'video': '.mp4',
    'audio': '.mp3',
    'file': '',
    'reel': '.mp4',
    'ig_reel': '.mp4',
}


def _extract_attachment_info(message_data):
    """Extract attachment type, URL, and full list from webhook message data."""
    attachments = message_data.get('attachments', [])
    if not attachments:
        return None, None, None, False
    
    first = attachments[0]
    att_type = first.get('type')
    att_url = first.get('payload', {}).get('url')
    
    # Stickers are images with a sticker_id
    sticker_id = first.get('payload', {}).get('sticker_id')
    if att_type == 'image' and sticker_id:
        att_type = 'sticker'
    
    return att_type, att_url, attachments, True


def _download_attachment(att_url, att_type, message_id):
    """
    Download attachment from Meta CDN and save locally.
    Returns the relative media path (e.g. 'attachments/2026/03/06/<uuid>.jpg')
    or None if download fails.
    """
    if not att_url:
        return None
    
    try:
        response = http_requests.get(att_url, timeout=30, stream=True)
        response.raise_for_status()
        
        # Determine file extension from Content-Type or fallback
        content_type = response.headers.get('Content-Type', '')
        ext = _ext_from_content_type(content_type) or ATTACHMENT_EXTENSIONS.get(att_type, '')
        
        # Organize by date: attachments/YYYY/MM/DD/
        date_path = timezone.now().strftime('%Y/%m/%d')
        relative_dir = os.path.join('attachments', date_path)
        full_dir = os.path.join(settings.MEDIA_ROOT, relative_dir)
        os.makedirs(full_dir, exist_ok=True)
        
        filename = f"{uuid.uuid4().hex}{ext}"
        relative_path = os.path.join(relative_dir, filename)
        full_path = os.path.join(settings.MEDIA_ROOT, relative_path)
        
        with open(full_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        file_size = os.path.getsize(full_path)
        logger.info(f"📥 Downloaded attachment: {relative_path} ({file_size} bytes)")
        return relative_path
        
    except Exception as e:
        logger.error(f"❌ Failed to download attachment for message {message_id}: {e}")
        return None


def _ext_from_content_type(content_type):
    """Map Content-Type header to file extension."""
    mapping = {
        'image/jpeg': '.jpg',
        'image/png': '.png',
        'image/gif': '.gif',
        'image/webp': '.webp',
        'video/mp4': '.mp4',
        'audio/mpeg': '.mp3',
        'audio/ogg': '.ogg',
        'audio/mp4': '.m4a',
        'audio/aac': '.aac',
        'application/pdf': '.pdf',
    }
    base_type = content_type.split(';')[0].strip().lower()
    return mapping.get(base_type)


@shared_task
def process_instagram_message(event):
    """Process Instagram message event"""
    try:
        sender_id = event.get('sender', {}).get('id')
        recipient_id = event.get('recipient', {}).get('id')
        message_data = event.get('message', {})
        message_text = message_data.get('text')
        message_id = message_data.get('mid')
        timestamp = event.get('timestamp')
        
        # Extract attachment info
        att_type, att_url, att_list, has_attachment = _extract_attachment_info(message_data)
        
        # ========== MESSAGE RECEIVED LOGGING ==========
        logger.info("=" * 80)
        logger.info(f"📩 INSTAGRAM MESSAGE RECEIVED")
        logger.info(f"   Message ID: {message_id}")
        logger.info(f"   From: {sender_id}")
        logger.info(f"   To (recipient/page_id): {recipient_id}")
        logger.info(f"   Timestamp: {timestamp}")
        logger.info(f"   Text: {message_text[:200] if message_text else '[No text]'}")
        if has_attachment:
            logger.info(f"   Attachment: type={att_type}, url={att_url[:100] if att_url else 'N/A'}")
            logger.info(f"   Total attachments: {len(att_list)}")
        logger.info("=" * 80)
        
        logger.info(f"🔄 Processing Instagram message {message_id} from {sender_id} to recipient {recipient_id}")
        
        # Skip messages with no text AND no attachments
        if not message_text and not has_attachment:
            logger.info(f"⏭️ Skipping empty Instagram message (no text, no attachments): {message_id}")
            return
        
        # Find the connected account
        # CRITICAL: For Instagram webhooks, recipient.id is the Facebook Page ID, NOT the Instagram account ID
        # According to API docs: Instagram messaging is accessed through the linked Facebook Page
        # Webhook format: recipient.id = page_id (Facebook Page ID)
        # We should look up by page_id first, as this is what webhooks actually send
        from django.db.models import Q
        
        logger.info(f"🔍 Looking up ConnectedAccount for recipient_id={recipient_id} (expected to be page_id)")
        
        try:
            # Strategy 1: Match by page_id (PRIMARY - this is what Instagram webhooks send)
            account = ConnectedAccount.objects.get(
                page_id=recipient_id,
                platform='instagram',
                status='active'
            )
            logger.info(f"✅ Found connected Instagram account by page_id: {account.page_name} (ID: {account.id}, page_id={account.page_id}, ig_id={account.instagram_id})")
        except ConnectedAccount.DoesNotExist:
            try:
                # Strategy 2: Match by instagram_user_id (fallback - in case webhook format differs)
                account = ConnectedAccount.objects.get(
                    instagram_user_id=recipient_id,
                    platform='instagram',
                    status='active'
                )
                logger.info(f"✅ Found connected Instagram account by instagram_user_id: {account.page_name} (page_id={account.page_id})")
                logger.warning(f"⚠️ Matched by instagram_user_id instead of page_id. Expected recipient_id={recipient_id} to be page_id.")
            except ConnectedAccount.DoesNotExist:
                try:
                    # Strategy 3: Match by instagram_id (app-scoped ID) - last resort
                    account = ConnectedAccount.objects.get(
                        instagram_id=recipient_id,
                        platform='instagram',
                        status='active'
                    )
                    logger.info(f"✅ Found connected Instagram account by instagram_id (app-scoped): {account.page_name} (page_id={account.page_id})")
                    logger.warning(f"⚠️ Matched by app-scoped instagram_id. Expected recipient_id={recipient_id} to be page_id.")
                except ConnectedAccount.DoesNotExist:
                    # Log all available accounts for debugging
                    available_accounts = ConnectedAccount.objects.filter(
                        platform='instagram',
                        status='active'
                    ).values('id', 'page_name', 'instagram_id', 'instagram_user_id', 'page_id')
                    
                    logger.error(
                        f"❌ No connected Instagram account found for recipient_id={recipient_id}\n"
                        f"   Expected recipient_id to be the Facebook Page ID (page_id) from webhook.\n"
                        f"   Available Instagram accounts:\n"
                        + "\n".join([
                            f"     - Account {acc['id']}: page_name={acc['page_name']}, "
                            f"page_id={acc['page_id']}, instagram_id={acc['instagram_id']}, "
                            f"instagram_user_id={acc['instagram_user_id']}"
                            for acc in available_accounts
                        ]) + "\n"
                        f"   💡 According to API docs, Instagram webhooks send recipient.id as the Facebook Page ID.\n"
                        f"   Make sure ConnectedAccount.page_id is set correctly during OAuth connection."
                    )
                    return
        
        # Fetch user info to get the real name
        # Instagram webhooks sometimes include username in the event
        participant_username = event.get('sender', {}).get('username', '')
        participant_name = f"Instagram User {sender_id[:8]}"  # Default fallback
        
        # Try to fetch user info from Graph API
        try:
            from connectors.services.instagram_service import InstagramService
            instagram_service = InstagramService()
            page_token = account.get_access_token()
            
            if page_token:
                user_info = instagram_service.get_user_info(sender_id, page_token)
                if user_info:
                    # Instagram might return name or username
                    if user_info.get('name'):
                        participant_name = user_info.get('name')
                    elif user_info.get('username'):
                        participant_name = user_info.get('username')
                        participant_username = user_info.get('username')
                    
                    if participant_name != f"Instagram User {sender_id[:8]}":
                        logger.info(f"👤 Fetched Instagram user name: {participant_name}")
                else:
                    # If we have username from webhook, use it
                    if participant_username:
                        participant_name = participant_username
                        logger.info(f"👤 Using username from webhook: {participant_username}")
                    else:
                        logger.debug(f"Could not fetch user name for {sender_id}, using default")
        except Exception as e:
            logger.warning(f"Failed to fetch Instagram user info for {sender_id}: {e}")
            # Fallback to username from webhook if available
            if participant_username:
                participant_name = participant_username
        
        # Find or create conversation
        # For Instagram, we need to fetch the conversation ID from the event
        conversation_id = event.get('conversation_id') or f"ig_{sender_id}_{recipient_id}"
        logger.info(f"💬 Processing conversation: {conversation_id}")
        
        conversation, created = Conversation.objects.get_or_create(
            platform_conv_id=conversation_id,
            defaults={
                'account': account,
                'participant_id': sender_id,
                'participant_name': participant_name,
                'participant_username': participant_username,
                'last_message_at': timezone.now(),
                'unread_count': 1,
                'status': 'active'
            }
        )
        
        # Update participant name if we got a better one (even for existing conversations)
        if not created:
            # Check if current name is generic and we have a better one
            if (conversation.participant_name.startswith("Instagram User") and 
                not participant_name.startswith("Instagram User")):
                conversation.participant_name = participant_name
                if participant_username:
                    conversation.participant_username = participant_username
                logger.info(f"📝 Updated participant name to: {participant_name}")
            
            # Update existing conversation
            conversation.last_message_at = timezone.now()
            conversation.unread_count += 1
            conversation.save()
            logger.info(f"📝 Updated existing conversation: ID={conversation.id}, participant={conversation.participant_name}, unread_count={conversation.unread_count}")
        else:
            logger.info(f"🆕 Created new conversation: ID={conversation.id}, participant={conversation.participant_name}, platform_conv_id={conversation_id}")
        
        # Download attachment locally if present
        local_attachment_url = att_url
        local_path = None
        if has_attachment and att_url:
            local_path = _download_attachment(att_url, att_type, message_id)
            if local_path:
                local_attachment_url = f"{settings.MEDIA_URL}{local_path}"
        
        # Transcribe audio attachments to text
        content = message_text or ''
        if att_type == 'audio' and local_path and not content:
            from stt.services.transcriber import transcribe_audio
            transcribed = transcribe_audio(local_path)
            if transcribed:
                content = transcribed
                logger.info(f"🎙️ Audio transcribed: '{content[:120]}...'")
            else:
                content = '[audio]'
        elif not content and has_attachment:
            content = f"[{att_type}]" if att_type else '[attachment]'
        
        # Create message record
        logger.info(f"💾 Saving message to database: mid={message_id}")
        message, msg_created = Message.objects.get_or_create(
            platform_msg_id=message_id,
            defaults={
                'conversation': conversation,
                'direction': 'inbound',
                'content': content,
                'sender_id': sender_id,
                'sender_name': conversation.participant_name,
                'attachment_type': att_type,
                'attachment_url': local_attachment_url,
                'attachments': att_list,
                'has_attachment': has_attachment,
                'is_ai_generated': False,
                'raw_data': event
            }
        )
        
        if msg_created:
            logger.info("=" * 80)
            logger.info(f"✅ INSTAGRAM MESSAGE SAVED SUCCESSFULLY")
            logger.info(f"   Message DB ID: {message.id}")
            logger.info(f"   Platform Message ID: {message_id}")
            logger.info(f"   Conversation ID: {conversation.id}")
            logger.info(f"   Participant: {conversation.participant_name} ({sender_id})")
            logger.info(f"   Content: {content[:200]}")
            if has_attachment:
                logger.info(f"   Attachment type: {att_type}")
                logger.info(f"   Attachment URL (local): {local_attachment_url}")
            logger.info(f"   Created at: {message.created_at}")
            logger.info("=" * 80)
            
            if message_text or has_attachment:
                logger.info(f"🤖 Queueing AI draft generation for message {message.id} in conversation {conversation.id}...")
                generate_ai_draft.delay(conversation_id=conversation.id, message_id=message.id)
                logger.info(f"✅ AI draft generation task queued successfully")
        else:
            logger.warning(f"⚠️ Message {message_id} already exists in database (DB ID: {message.id}), skipping duplicate")
        
    except Exception as e:
        logger.error(f"❌ Error processing Instagram message: {e}", exc_info=True)
        raise


@shared_task
def process_messenger_message(event):
    """Process Messenger message event"""
    try:
        sender_id = event.get('sender', {}).get('id')
        recipient_id = event.get('recipient', {}).get('id')
        message_data = event.get('message', {})
        message_text = message_data.get('text')
        message_id = message_data.get('mid')
        timestamp = event.get('timestamp')
        
        # Extract attachment info
        att_type, att_url, att_list, has_attachment = _extract_attachment_info(message_data)
        
        # ========== MESSAGE RECEIVED LOGGING ==========
        logger.info("=" * 80)
        logger.info(f"📩 MESSENGER MESSAGE RECEIVED")
        logger.info(f"   Message ID: {message_id}")
        logger.info(f"   From: {sender_id}")
        logger.info(f"   To (recipient/page_id): {recipient_id}")
        logger.info(f"   Timestamp: {timestamp}")
        logger.info(f"   Text: {message_text[:200] if message_text else '[No text]'}")
        if has_attachment:
            logger.info(f"   Attachment: type={att_type}, url={att_url[:100] if att_url else 'N/A'}")
            logger.info(f"   Total attachments: {len(att_list)}")
        logger.info("=" * 80)
        
        logger.info(f"🔄 Processing Messenger message {message_id} from {sender_id} to recipient {recipient_id}")
        
        # Skip messages with no text AND no attachments
        if not message_text and not has_attachment:
            logger.info(f"⏭️ Skipping empty Messenger message (no text, no attachments): {message_id}")
            return
        
        # Find the connected account (recipient is the page)
        # For Messenger, recipient_id should match page_id
        logger.info(f"🔍 Looking up ConnectedAccount for recipient_id={recipient_id} (expected to be page_id)")
        
        try:
            account = ConnectedAccount.objects.get(
                page_id=recipient_id,
                platform='messenger',
                status='active'
            )
            logger.info(f"✅ Found connected Messenger account: {account.page_name} (ID: {account.id}, page_id={account.page_id})")
        except ConnectedAccount.DoesNotExist:
            # Log all available accounts for debugging
            available_accounts = ConnectedAccount.objects.filter(
                platform='messenger',
                status='active'
            ).values('id', 'page_name', 'page_id')
            
            logger.error(
                f"❌ No connected Messenger account found for page_id={recipient_id}\n"
                f"   Available Messenger accounts:\n"
                + "\n".join([
                    f"     - Account {acc['id']}: page_name={acc['page_name']}, page_id={acc['page_id']}"
                    for acc in available_accounts
                ]) + "\n"
                f"   💡 Tip: Make sure the page_id stored during OAuth matches the recipient_id from webhooks."
            )
            return
        
        # Fetch user info to get the real name
        participant_name = f"Messenger User {sender_id[:8]}"  # Default fallback
        participant_username = ''
        
        try:
            from connectors.services.messenger_service import MessengerService
            messenger_service = MessengerService()
            page_token = account.get_access_token()
            
            if page_token:
                user_info = messenger_service.get_user_info(sender_id, page_token)
                if user_info and user_info.get('name'):
                    participant_name = user_info.get('name')
                    participant_username = user_info.get('username', '')
                    logger.info(f"👤 Fetched user name: {participant_name}")
                else:
                    logger.debug(f"Could not fetch user name for {sender_id}, using default")
        except Exception as e:
            logger.warning(f"Failed to fetch user info for {sender_id}: {e}")
        
        # Find or create conversation
        conversation_id = f"msg_{sender_id}_{recipient_id}"
        logger.info(f"💬 Processing conversation: {conversation_id}")
        
        conversation, created = Conversation.objects.get_or_create(
            platform_conv_id=conversation_id,
            defaults={
                'account': account,
                'participant_id': sender_id,
                'participant_name': participant_name,
                'participant_username': participant_username,
                'last_message_at': timezone.now(),
                'unread_count': 1,
                'status': 'active'
            }
        )
        
        # Update participant name if we got a better one (even for existing conversations)
        if not created:
            # Check if current name is generic and we have a better one
            if (conversation.participant_name.startswith("Messenger User") and 
                not participant_name.startswith("Messenger User")):
                conversation.participant_name = participant_name
                if participant_username:
                    conversation.participant_username = participant_username
                logger.info(f"📝 Updated participant name to: {participant_name}")
            
            # Update existing conversation
            conversation.last_message_at = timezone.now()
            conversation.unread_count += 1
            conversation.save()
            logger.info(f"📝 Updated existing conversation: ID={conversation.id}, participant={conversation.participant_name}, unread_count={conversation.unread_count}")
        else:
            logger.info(f"🆕 Created new conversation: ID={conversation.id}, participant={conversation.participant_name}, platform_conv_id={conversation_id}")
        
        # Download attachment locally if present
        local_attachment_url = att_url
        local_path = None
        if has_attachment and att_url:
            local_path = _download_attachment(att_url, att_type, message_id)
            if local_path:
                local_attachment_url = f"{settings.MEDIA_URL}{local_path}"
        
        # Transcribe audio attachments to text
        content = message_text or ''
        if att_type == 'audio' and local_path and not content:
            from stt.services.transcriber import transcribe_audio
            transcribed = transcribe_audio(local_path)
            if transcribed:
                content = transcribed
                logger.info(f"🎙️ Audio transcribed: '{content[:120]}...'")
            else:
                content = '[audio]'
        elif not content and has_attachment:
            content = f"[{att_type}]" if att_type else '[attachment]'
        
        # Create message record
        logger.info(f"💾 Saving message to database: mid={message_id}")
        message, msg_created = Message.objects.get_or_create(
            platform_msg_id=message_id,
            defaults={
                'conversation': conversation,
                'direction': 'inbound',
                'content': content,
                'sender_id': sender_id,
                'sender_name': conversation.participant_name,
                'attachment_type': att_type,
                'attachment_url': local_attachment_url,
                'attachments': att_list,
                'has_attachment': has_attachment,
                'is_ai_generated': False,
                'raw_data': event
            }
        )
        
        if msg_created:
            logger.info("=" * 80)
            logger.info(f"✅ MESSENGER MESSAGE SAVED SUCCESSFULLY")
            logger.info(f"   Message DB ID: {message.id}")
            logger.info(f"   Platform Message ID: {message_id}")
            logger.info(f"   Conversation ID: {conversation.id}")
            logger.info(f"   Participant: {conversation.participant_name} ({sender_id})")
            logger.info(f"   Content: {content[:200]}")
            if has_attachment:
                logger.info(f"   Attachment type: {att_type}")
                logger.info(f"   Attachment URL (local): {local_attachment_url}")
            logger.info(f"   Created at: {message.created_at}")
            logger.info("=" * 80)
            
            if message_text or has_attachment:
                logger.info(f"🤖 Queueing AI draft generation for message {message.id} in conversation {conversation.id}...")
                generate_ai_draft.delay(conversation_id=conversation.id, message_id=message.id)
                logger.info(f"✅ AI draft generation task queued successfully")
        else:
            logger.warning(f"⚠️ Message {message_id} already exists in database (DB ID: {message.id}), skipping duplicate")
        
    except Exception as e:
        logger.error(f"❌ Error processing Messenger message: {e}", exc_info=True)
        raise


@shared_task
def generate_ai_draft(conversation_id, message_id):
    """
    Generate AI draft response using RAG + LLM
    
    This task creates a draft that requires human approval before sending:
    1. Uses ResponseGenerator to create AI draft with full metrics
    2. Saves draft to AIResponseDraft model
    3. Optionally auto-sends if confidence is high enough
    
    Human-in-the-loop flow:
    - Draft is created with status='pending'
    - User reviews draft in frontend
    - User approves/edits/rejects draft
    - If approved, draft is sent via send_approved_draft task
    """
    try:
        start_time = time.time()
        
        message = Message.objects.get(id=message_id)
        conversation = Conversation.objects.get(id=conversation_id)
        
        logger.info(f"🤖 Generating AI draft for message {message_id} in conversation {conversation_id}")
        logger.info(f"   Message: '{message.content[:100]}...'")
        logger.info(f"   Has attachment: {message.has_attachment}, Type: {message.attachment_type}")
        
        from ai_engine.agents.response_generator import ResponseGenerator
        generator = ResponseGenerator()
        
        is_image = message.has_attachment and message.attachment_type in ('image', 'sticker')
        is_image_only = is_image and (not message.content or message.content.startswith('['))
        
        if is_image_only:
            # Facebook often sends text + image as two separate messages.
            # Check if a recent text-only message from the same sender exists
            # (within 60 seconds) and merge them into a single draft.
            recent_cutoff = message.created_at - timedelta(seconds=60)
            recent_text_msg = Message.objects.filter(
                conversation_id=conversation_id,
                sender_id=message.sender_id,
                direction='inbound',
                has_attachment=False,
                created_at__gte=recent_cutoff,
                created_at__lt=message.created_at,
            ).exclude(
                content=''
            ).order_by('-created_at').first()
            
            if recent_text_msg:
                logger.info(f"🔗 Found recent text message {recent_text_msg.id} "
                            f"('{recent_text_msg.content[:60]}...') to merge with image")
                
                # Delete any pending draft created for that text message
                deleted_count, _ = AIResponseDraft.objects.filter(
                    inbound_message=recent_text_msg,
                    status='pending',
                ).delete()
                if deleted_count:
                    logger.info(f"🗑️ Deleted {deleted_count} pending text-only draft(s) — "
                                f"will create combined text+image draft instead")
                
                # Temporarily set the image message's content to the text so
                # generate_draft_with_image sees has_text=True
                message.content = recent_text_msg.content
                draft = generator.generate_draft_with_image(message, conversation)
            else:
                logger.info(f"🖼️ Standalone image message — using vision + RAG pipeline")
                draft = generator.generate_draft_with_image(message, conversation)
        elif is_image:
            logger.info(f"🖼️ Image+text message — using vision + RAG pipeline")
            draft = generator.generate_draft_with_image(message, conversation)
        elif message.has_attachment and message.attachment_type == 'audio':
            # Audio was already transcribed to text in process_*_message.
            # Route through the normal text RAG pipeline.
            logger.info(f"🎙️ Audio message (transcribed) — using text RAG pipeline")
            draft = generator.generate_draft(message, conversation)
        else:
            # Text-only message: check if a recent image-only message from same sender
            # already produced a pending draft (reverse timing — image arrived first).
            recent_cutoff = message.created_at - timedelta(seconds=60)
            recent_image_msg = Message.objects.filter(
                conversation_id=conversation_id,
                sender_id=message.sender_id,
                direction='inbound',
                has_attachment=True,
                attachment_type__in=('image', 'sticker'),
                created_at__gte=recent_cutoff,
                created_at__lt=message.created_at,
            ).order_by('-created_at').first()
            
            if recent_image_msg:
                logger.info(f"🔗 Found recent image message {recent_image_msg.id} to merge with this text")
                
                deleted_count, _ = AIResponseDraft.objects.filter(
                    inbound_message=recent_image_msg,
                    status='pending',
                ).delete()
                if deleted_count:
                    logger.info(f"🗑️ Deleted {deleted_count} pending image-only draft(s) — "
                                f"will create combined text+image draft instead")
                
                # Use the image message but inject our text content
                recent_image_msg.content = message.content
                draft = generator.generate_draft_with_image(recent_image_msg, conversation)
            else:
                draft = generator.generate_draft(message, conversation)
        
        # Log detailed metrics
        logger.info(f"✅ AI draft {draft.id} created successfully!")
        logger.info(f"   📝 Intent: {draft.detected_intent} ({draft.intent_confidence:.0%} confidence)")
        logger.info(f"   📚 RAG: {draft.rag_chunks_retrieved} chunks retrieved")
        logger.info(f"   📊 Metrics: MRR={draft.mrr:.3f}, NDCG={draft.ndcg:.3f}")
        logger.info(f"   🎯 Response confidence: {draft.response_confidence:.0%}")
        logger.info(f"   ⏱️ Generation time: {draft.generation_time_ms}ms")
        logger.info(f"   ⏱️ Total latency: {draft.total_latency_ms}ms")
        
        # Optional: Auto-send if confidence is high enough
        if AI_AUTO_SEND_ENABLED and draft.response_confidence >= AI_AUTO_SEND_CONFIDENCE_THRESHOLD:
            logger.info(f"🚀 Auto-sending draft (confidence {draft.response_confidence:.0%} >= {AI_AUTO_SEND_CONFIDENCE_THRESHOLD:.0%})")
            send_approved_draft.delay(draft_id=draft.id)
        else:
            logger.info(f"📋 Draft queued for human review (confidence {draft.response_confidence:.0%})")
        
        return {
            'draft_id': draft.id,
            'status': draft.status,
            'confidence': draft.response_confidence,
            'total_time_ms': draft.total_latency_ms,
            'mrr': draft.mrr,
            'ndcg': draft.ndcg,
        }
        
    except Message.DoesNotExist:
        logger.error(f"❌ Message {message_id} not found")
        return {'error': f'Message {message_id} not found'}
    except Conversation.DoesNotExist:
        logger.error(f"❌ Conversation {conversation_id} not found")
        return {'error': f'Conversation {conversation_id} not found'}
    except Exception as e:
        logger.error(f"❌ Error generating AI draft: {e}", exc_info=True)
        raise


@shared_task
def send_approved_draft(draft_id, edited_content=None):
    """
    Send an approved AI draft response
    
    This task:
    1. Retrieves the draft
    2. Sends the response via appropriate platform API
    3. Updates draft status
    4. Creates Message record
    
    Args:
        draft_id: ID of the AIResponseDraft to send
        edited_content: Optional edited content (if user modified the draft)
    """
    try:
        start_time = time.time()
        
        draft = AIResponseDraft.objects.select_related(
            'conversation', 
            'conversation__account',
            'inbound_message'
        ).get(id=draft_id)
        
        if draft.status not in ['pending', 'approved']:
            logger.warning(f"⚠️ Draft {draft_id} has status '{draft.status}', cannot send")
            return {'error': f'Draft status is {draft.status}, cannot send'}
        
        conversation = draft.conversation
        account = conversation.account
        
        # Use edited content if provided, otherwise use original draft
        content_to_send = edited_content or draft.draft_content
        
        logger.info(f"📤 Sending approved draft {draft_id} to {account.platform}")
        
        # Send via appropriate service
        if account.platform == 'instagram':
            from connectors.services.instagram_service import InstagramService
            service = InstagramService()
            result = service.send_message(
                page_id=account.page_id,
                recipient_id=conversation.participant_id,
                text=content_to_send,
                page_token=account.get_access_token()
            )
        else:  # messenger
            from connectors.services.messenger_service import MessengerService
            service = MessengerService()
            result = service.send_message(
                page_token=account.get_access_token(),
                recipient_id=conversation.participant_id,
                text=content_to_send
            )
        
        # Check if send was successful
        if 'error' in result:
            logger.error(f"❌ Failed to send draft: {result.get('error')}")
            draft.status = 'failed'
            draft.debug_logs = draft.debug_logs + [{'step': 'send_failed', 'error': str(result.get('error'))}]
            draft.save()
            raise Exception(f"Failed to send message: {result.get('error')}")
        
        # Create sent message record
        sent_message = Message.objects.create(
            conversation=conversation,
            platform_msg_id=result.get('message_id', f"ai_{draft_id}_{int(time.time())}"),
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
        draft.save()
        
        # Update conversation
        conversation.last_message_at = sent_message.created_at
        conversation.save()
        
        total_time = int((time.time() - start_time) * 1000)
        logger.info(f"🎉 Draft {draft_id} sent successfully! Message ID: {sent_message.id}")
        
        return {
            'draft_id': draft_id,
            'message_id': sent_message.id,
            'status': 'sent',
            'total_time_ms': total_time
        }
        
    except AIResponseDraft.DoesNotExist:
        logger.error(f"❌ Draft {draft_id} not found")
        return {'error': f'Draft {draft_id} not found'}
    except Exception as e:
        logger.error(f"❌ Error sending draft: {e}", exc_info=True)
        raise


@shared_task
def generate_ai_response(conversation_id, message_id):
    """
    Legacy task - redirects to generate_ai_draft
    
    Kept for backward compatibility. Use generate_ai_draft instead.
    """
    logger.info(f"⚠️ generate_ai_response is deprecated, using generate_ai_draft instead")
    return generate_ai_draft(conversation_id, message_id)


@shared_task
def cleanup_old_webhook_events():
    """Clean up old webhook events (run daily)"""
    from datetime import timedelta
    
    cutoff_date = timezone.now() - timedelta(days=7)
    
    deleted_count, _ = WebhookEvent.objects.filter(
        created_at__lt=cutoff_date,
        processed=True
    ).delete()
    
    logger.info(f"🧹 Cleaned up {deleted_count} old webhook events")
    return deleted_count


@shared_task
def expire_old_drafts():
    """
    Expire old pending drafts (run hourly)
    
    Drafts older than 24 hours that haven't been reviewed
    are marked as expired to keep the queue manageable.
    """
    from datetime import timedelta
    
    # Get expiry threshold from settings or default to 24 hours
    expiry_hours = getattr(settings, 'AI_DRAFT_EXPIRY_HOURS', 24)
    cutoff_date = timezone.now() - timedelta(hours=expiry_hours)
    
    expired_count = AIResponseDraft.objects.filter(
        status='pending',
        created_at__lt=cutoff_date
    ).update(status='expired')
    
    if expired_count > 0:
        logger.info(f"⏰ Expired {expired_count} old drafts (older than {expiry_hours}h)")
    
    return expired_count


@shared_task
def get_draft_stats():
    """
    Get statistics about AI drafts (for monitoring)
    """
    from django.db.models import Avg, Count
    
    stats = AIResponseDraft.objects.aggregate(
        total_drafts=Count('id'),
        pending_count=Count('id', filter=models.Q(status='pending')),
        approved_count=Count('id', filter=models.Q(status='approved')),
        rejected_count=Count('id', filter=models.Q(status='rejected')),
        edited_count=Count('id', filter=models.Q(status='edited')),
        expired_count=Count('id', filter=models.Q(status='expired')),
        avg_confidence=Avg('response_confidence'),
        avg_generation_time=Avg('generation_time_ms'),
        avg_total_latency=Avg('total_latency_ms'),
        avg_mrr=Avg('retrieval_metrics__mrr'),
    )
    
    logger.info(f"📊 Draft Stats: {stats}")
    return stats

