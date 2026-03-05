from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.http import HttpResponse
from django.conf import settings
from .tasks import process_instagram_message, process_messenger_message
from .models import WebhookEvent
import json
import logging

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def instagram_webhook(request):
    """Handle Instagram webhook verification and events"""
    
    # 1. Handle GET request for webhook verification
    if request.method == 'GET':
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')
        
        logger.info(f"Instagram webhook verification - mode: {mode}, token: {token}, challenge: {challenge}")
        
        # Check if mode and token match
        if mode == 'subscribe' and token == settings.WEBHOOK_VERIFY_TOKEN and challenge:
            logger.info(f"✅ Instagram webhook verified successfully! Returning challenge: {challenge}")
            # CRITICAL: Return plain text, not JSON! Meta expects exact challenge string.
            return HttpResponse(challenge, content_type='text/plain', status=200)
        else:
            logger.warning(f"❌ Instagram webhook verification failed - mode: {mode}, token: {token}")
            return HttpResponse("Verification failed", content_type='text/plain', status=403)
    
    # 2. Handle POST request for webhook events
    elif request.method == 'POST':
        # Parse JSON body (Meta sends JSON) - use raw body, not DRF's parsed data
        try:
            if hasattr(request, 'body') and request.body:
                data = json.loads(request.body.decode('utf-8'))
            else:
                logger.error("❌ No request body found")
                return HttpResponse("No body", status=400)
        except (json.JSONDecodeError, AttributeError, UnicodeDecodeError) as e:
            logger.error(f"❌ Failed to parse webhook JSON body: {e}")
            return HttpResponse("Invalid JSON", status=400)
        
        logger.info(f"📩 Instagram webhook received - Object: {data.get('object')}, Entries: {len(data.get('entry', []))}")
        logger.debug(f"📩 Full payload: {json.dumps(data, indent=2)}")
        
        # Store webhook event for debugging
        webhook_event = WebhookEvent.objects.create(
            platform='instagram',
            event_type=data.get('object', 'unknown'),
            raw_payload=data,
            processed=False
        )
        
        try:
            # Process Instagram messaging events
            if data.get('object') == 'instagram':
                entries = data.get('entry', [])
                logger.info(f"📦 Processing {len(entries)} entry/entries")
                
                if not entries:
                    logger.warning("⚠️ No entries in webhook payload")
                
                for entry in entries:
                    messaging = entry.get('messaging', [])
                    logger.info(f"📨 Found {len(messaging)} messaging event(s) in entry")
                    
                    if not messaging:
                        logger.warning("⚠️ No messaging events in entry")
                        continue
                    
                    for event in messaging:
                        sender_id = event.get('sender', {}).get('id')
                        # CRITICAL: For Instagram webhooks, recipient.id is the Facebook Page ID (page_id)
                        # NOT the Instagram account ID. This matches the API docs where Instagram messaging
                        # is accessed through the linked Facebook Page.
                        recipient_id = event.get('recipient', {}).get('id')
                        message = event.get('message', {})
                        
                        if not sender_id:
                            logger.warning(f"⚠️ Event missing sender ID: {event}")
                            continue
                        
                        if not recipient_id:
                            # Try to get recipient from entry level (entry.id is also the page_id)
                            recipient_id = entry.get('id')  # Page ID at entry level
                            if recipient_id:
                                event['recipient'] = {'id': recipient_id}
                                logger.info(f"📌 Using entry.id as recipient_id (page_id): {recipient_id}")
                            else:
                                logger.warning(f"⚠️ Event missing recipient ID: {event}")
                                continue
                        
                        # Log what we're using for recipient (should be page_id for Instagram)
                        logger.debug(f"📌 Instagram webhook recipient_id={recipient_id} (expected to be Facebook Page ID)")
                        
                        if message:
                            message_text = message.get('text')
                            message_id = message.get('mid')
                            attachments = message.get('attachments', [])
                            
                            # ========== WEBHOOK: MESSAGE RECEIVED ==========
                            logger.info("")
                            logger.info("🔔" * 40)
                            logger.info(f"📬 INSTAGRAM WEBHOOK: NEW MESSAGE RECEIVED")
                            logger.info(f"   Message ID (mid): {message_id}")
                            logger.info(f"   From (sender): {sender_id}")
                            logger.info(f"   To (recipient/page_id): {recipient_id}")
                            logger.info(f"   Text: {message_text[:150] if message_text else '[No text]'}")
                            if attachments:
                                for att in attachments:
                                    logger.info(f"   Attachment: type={att.get('type')}, url={att.get('payload', {}).get('url', 'N/A')[:100]}")
                            logger.info("🔔" * 40)
                            logger.info("")
                            
                            # Skip messages with neither text nor attachments
                            if not message_text and not attachments:
                                logger.warning(f"⚠️ Message {message_id} has no text and no attachments, skipping")
                                continue
                            
                            # Ensure recipient is in event dict for task processing
                            if not event.get('recipient'):
                                event['recipient'] = {'id': recipient_id}
                            
                            # Process message asynchronously with Celery
                            logger.info(f"🚀 Queueing Celery task: process_instagram_message")
                            logger.info(f"   Task params: mid={message_id}, sender={sender_id}, recipient={recipient_id}")
                            try:
                                event_copy = json.loads(json.dumps(event))
                                task_result = process_instagram_message.delay(event_copy)
                                logger.info(f"✅ Celery task queued successfully")
                                logger.info(f"   Task ID: {task_result.id}")
                                logger.info(f"   Message ID: {message_id}")
                            except Exception as celery_error:
                                logger.error(f"❌ Failed to queue Celery task: {celery_error}", exc_info=True)
                        else:
                            logger.warning(f"⚠️ Event has no message field: {event}")
            else:
                logger.warning(f"⚠️ Unexpected object type: {data.get('object')}")
            
            # Mark webhook as processed
            webhook_event.processed = True
            webhook_event.save()
            
        except Exception as e:
            logger.error(f"❌ Error processing Instagram webhook: {e}", exc_info=True)
            webhook_event.error_message = str(e)
            webhook_event.save()
        
        # CRITICAL: Return plain text "EVENT_RECEIVED" (not JSON) - Meta expects this exact format
        return HttpResponse("EVENT_RECEIVED", content_type='text/plain', status=200)
    
    return HttpResponse("Method Not Allowed", status=405)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def messenger_webhook(request):
    """Handle Messenger webhook verification and events"""
    
    print(f"Messenger webhook received: {request.body}")
    # 1. Handle GET request for webhook verification
    if request.method == 'GET':
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')
        
        logger.info(f"Messenger webhook verification - mode: {mode}, token: {token}, challenge: {challenge}")
        
        # Check if mode and token match
        if mode == 'subscribe' and token == settings.WEBHOOK_VERIFY_TOKEN and challenge:
            logger.info(f"✅ Messenger webhook verified successfully! Returning challenge: {challenge}")
            # CRITICAL: Return plain text, not JSON! Meta expects exact challenge string.
            return HttpResponse(challenge, content_type='text/plain', status=200)
        else:
            logger.warning(f"❌ Messenger webhook verification failed")
            return HttpResponse("Verification failed", content_type='text/plain', status=403)
    
    # 2. Handle POST request for webhook events
    elif request.method == 'POST':
        print(f"Messenger webhook received:")
        # Parse JSON body (Meta sends JSON) - use raw body,    not DRF's parsed data
        try:
            if hasattr(request, 'body') and request.body:
                data = json.loads(request.body.decode('utf-8'))
            else:
                logger.error("❌ No request body found")
                return HttpResponse("No body", status=400)
        except (json.JSONDecodeError, AttributeError, UnicodeDecodeError) as e:
            logger.error(f"❌ Failed to parse webhook JSON body: {e}")
            return HttpResponse("Invalid JSON", status=400)
        
        logger.info(f"📩 Messenger webhook received - Object: {data.get('object')}, Entries: {len(data.get('entry', []))}")
        logger.debug(f"📩 Full payload: {json.dumps(data, indent=2)}")
        
        # Store webhook event for debugging
        webhook_event = WebhookEvent.objects.create(
            platform='messenger',
            event_type=data.get('object', 'unknown'),
            raw_payload=data,
            processed=False
        )
        
        try:
            # Process Messenger messaging events
            if data.get('object') == 'page':
                entries = data.get('entry', [])
                logger.info(f"📦 Processing {len(entries)} entry/entries")
                
                if not entries:
                    logger.warning("⚠️ No entries in webhook payload")
                
                for entry in entries:
                    messaging = entry.get('messaging', [])
                    logger.info(f"📨 Found {len(messaging)} messaging event(s) in entry")
                    
                    if not messaging:
                        logger.warning("⚠️ No messaging events in entry")
                        continue
                    
                    for event in messaging:
                        sender_id = event.get('sender', {}).get('id')
                        recipient_id = event.get('recipient', {}).get('id')
                        message = event.get('message', {})
                        
                        if not sender_id:
                            logger.warning(f"⚠️ Event missing sender ID: {event}")
                            continue
                        
                        if not recipient_id:
                            # Try to get recipient from entry level (page ID)
                            recipient_id = entry.get('id')  # Page ID might be at entry level
                            if recipient_id:
                                event['recipient'] = {'id': recipient_id}
                            else:
                                logger.warning(f"⚠️ Event missing recipient ID: {event}")
                                continue
                        
                        if message:
                            message_text = message.get('text')
                            message_id = message.get('mid')
                            attachments = message.get('attachments', [])
                            
                            # ========== WEBHOOK: MESSAGE RECEIVED ==========
                            logger.info("")
                            logger.info("🔔" * 40)
                            logger.info(f"📬 MESSENGER WEBHOOK: NEW MESSAGE RECEIVED")
                            logger.info(f"   Message ID (mid): {message_id}")
                            logger.info(f"   From (sender): {sender_id}")
                            logger.info(f"   To (recipient/page_id): {recipient_id}")
                            logger.info(f"   Text: {message_text[:150] if message_text else '[No text]'}")
                            if attachments:
                                for att in attachments:
                                    logger.info(f"   Attachment: type={att.get('type')}, url={att.get('payload', {}).get('url', 'N/A')[:100]}")
                            logger.info("🔔" * 40)
                            logger.info("")
                            
                            # Skip messages with neither text nor attachments
                            if not message_text and not attachments:
                                logger.warning(f"⚠️ Message {message_id} has no text and no attachments, skipping")
                                continue
                            
                            # Ensure recipient is in event dict for task processing
                            if not event.get('recipient'):
                                event['recipient'] = {'id': recipient_id}
                            
                            # Process message asynchronously with Celery
                            logger.info(f"🚀 Queueing Celery task: process_messenger_message")
                            logger.info(f"   Task params: mid={message_id}, sender={sender_id}, recipient={recipient_id}")
                            try:
                                event_copy = json.loads(json.dumps(event))
                                task_result = process_messenger_message.delay(event_copy)
                                logger.info(f"✅ Celery task queued successfully")
                                logger.info(f"   Task ID: {task_result.id}")
                                logger.info(f"   Message ID: {message_id}")
                            except Exception as celery_error:
                                logger.error(f"❌ Failed to queue Celery task: {celery_error}", exc_info=True)
                        else:
                            logger.warning(f"⚠️ Event has no message field: {event}")
            else:
                logger.warning(f"⚠️ Unexpected object type: {data.get('object')}")
            
            # Mark webhook as processed
            webhook_event.processed = True
            webhook_event.save()
            
        except Exception as e:
            logger.error(f"❌ Error processing Messenger webhook: {e}", exc_info=True)
            webhook_event.error_message = str(e)
            webhook_event.save()
        
        # CRITICAL: Return plain text "EVENT_RECEIVED" (not JSON) - Meta expects this exact format
        return HttpResponse("EVENT_RECEIVED", content_type='text/plain', status=200)
    
    return HttpResponse("Method Not Allowed", status=405)

