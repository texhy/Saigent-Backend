# Backend Changes Report for saigent-fe-v1

## Executive Summary

After analyzing the requirements for the new `saigent-fe-v1` frontend against the existing Django backend (`saigent-backend`), this report outlines necessary backend modifications and additions to fully support the new user experience.

**Overall Assessment:** The backend is ~70% ready. Key additions needed:
1. Document file upload endpoint
2. Real-time message polling support
3. Messaging analytics endpoint
4. Session initialization improvements
5. CORS and cookie configuration for frontend integration

---

## Current Backend API Inventory

### Connectors (`/connectors/`)
| Endpoint | Method | Status | Notes |
|----------|--------|--------|-------|
| `/connectors/instagram/login/` | GET | ✅ Ready | Redirects to Meta OAuth |
| `/connectors/instagram/callback/` | GET | ✅ Ready | Handles OAuth callback |
| `/connectors/messenger/login/` | GET | ✅ Ready | Redirects to Meta OAuth |
| `/connectors/messenger/callback/` | GET | ✅ Ready | Handles OAuth callback |
| `/connectors/accounts/` | GET | ✅ Ready | Returns connected accounts |
| `/connectors/accounts/<id>/disconnect/` | POST | ✅ Ready | Disconnects account |
| `/connectors/accounts/<id>/reconnect/` | POST | ✅ Ready | Reconnects account |

### Messaging (`/messaging/`)
| Endpoint | Method | Status | Notes |
|----------|--------|--------|-------|
| `/messaging/webhooks/instagram/` | GET/POST | ✅ Ready | Webhook verification + events |
| `/messaging/webhooks/messenger/` | GET/POST | ✅ Ready | Webhook verification + events |
| `/messaging/conversations/` | GET | ⚠️ Needs Update | Add `since` param for polling |
| `/messaging/conversations/<id>/messages/` | GET | ⚠️ Needs Update | Add `since` param for polling |
| `/messaging/conversations/<id>/send/` | POST | ✅ Ready | Sends message via Graph API |
| `/messaging/stats/` | GET | ❌ Missing | Analytics endpoint needed |

### Knowledge (`/knowledge/`)
| Endpoint | Method | Status | Notes |
|----------|--------|--------|-------|
| `/knowledge/upload/website/` | POST | ✅ Ready | Website URL scraping |
| `/knowledge/upload/document/` | POST | ❌ Missing | File upload needed |
| `/knowledge/bases/` | GET | ✅ Ready | List knowledge bases |
| `/knowledge/bases/<id>/` | GET | ✅ Ready | Get single KB details |
| `/knowledge/bases/<id>/delete/` | DELETE | ✅ Ready | Delete KB |
| `/knowledge/test-retrieval/` | POST | ✅ Ready | Test RAG search |
| `/knowledge/stats/` | GET | ✅ Ready | KB statistics |

---

## Required Backend Changes

### 1. Document File Upload Endpoint (HIGH PRIORITY)

**Why:** Frontend Phase 3 requires document upload (PDF, DOCX, TXT). Currently only website URL upload exists.

**File:** `knowledge/views.py`

```python
# ADD THIS NEW ENDPOINT

import os
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile

ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.txt', '.doc', '.md', '.csv'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

@api_view(['POST'])
def upload_document(request):
    """Upload document file for RAG processing"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    file = request.FILES.get('file')
    if not file:
        return Response({"error": "No file provided"}, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate file extension
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return Response({
            "error": f"File type not supported. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate file size
    if file.size > MAX_FILE_SIZE:
        return Response({
            "error": f"File too large. Maximum size: {MAX_FILE_SIZE // (1024*1024)}MB"
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # Save file
        file_path = f"uploads/{session_id}/{file.name}"
        saved_path = default_storage.save(file_path, ContentFile(file.read()))
        
        # Create knowledge base entry
        kb = KnowledgeBase.objects.create(
            session_id=session_id,
            source_type='document',
            source_url=saved_path,
            source_title=file.name,
            status='processing'
        )
        
        # Process document asynchronously
        process_document_upload.delay(kb.id, saved_path)
        
        logger.info(f"📄 Document upload initiated: {file.name} (KB ID: {kb.id})")
        
        return Response({
            "knowledge_base_id": kb.id,
            "filename": file.name,
            "status": "processing",
            "message": "Document is being processed. This may take a few minutes."
        }, status=status.HTTP_202_ACCEPTED)
        
    except Exception as e:
        logger.error(f"❌ Error uploading document: {e}", exc_info=True)
        return Response({
            "error": "Failed to upload document",
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
```

**URL:** Add to `knowledge/urls.py`:
```python
path('upload/document/', views.upload_document, name='upload-document'),
```

**Celery Task:** Add to `knowledge/tasks.py`:
```python
@shared_task
def process_document_upload(kb_id, file_path):
    """Process uploaded document for RAG"""
    from .models import KnowledgeBase
    from .services.embedder import TextEmbedder
    from .services.document_parser import DocumentParser  # New service needed
    
    kb = KnowledgeBase.objects.get(id=kb_id)
    
    try:
        parser = DocumentParser()
        text_content = parser.parse(file_path)
        
        embedder = TextEmbedder()
        chunks = embedder.chunk_text(text_content, metadata={'source': kb.source_title})
        embedded_chunks = embedder.embed_chunks(chunks)
        
        # Save chunks to database (same as website processing)
        # ... (reuse existing logic)
        
        kb.status = 'ready'
        kb.save()
        
    except Exception as e:
        kb.status = 'failed'
        kb.error_message = str(e)
        kb.save()
```

---

### 2. Messaging Polling Support (HIGH PRIORITY)

**Why:** Frontend needs to poll for new messages without WebSocket. Current endpoints don't support `since` parameter.

**File:** `messaging/views.py`

**Update `get_conversations`:**
```python
@api_view(['GET'])
def get_conversations(request):
    """Get all conversations for connected accounts in current session"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get filter parameters
    account_id = request.GET.get('account_id')
    platform = request.GET.get('platform')
    since = request.GET.get('since')  # NEW: ISO timestamp for polling
    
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
    
    # NEW: Filter by since timestamp for polling
    if since:
        from django.utils.dateparse import parse_datetime
        since_dt = parse_datetime(since)
        if since_dt:
            conversations = conversations.filter(updated_at__gt=since_dt)
    
    conversations = conversations.order_by('-last_message_at')[:50]
    
    serializer = ConversationSerializer(conversations, many=True)
    
    # NEW: Include server timestamp for next poll
    from django.utils import timezone
    
    logger.info(f"Retrieved {len(conversations)} conversations for session {session_id}")
    return Response({
        "conversations": serializer.data,
        "count": len(conversations),
        "server_time": timezone.now().isoformat()  # NEW: For next poll
    })
```

**Update `get_messages`:**
```python
@api_view(['GET'])
def get_messages(request, conversation_id):
    """Get messages for a specific conversation"""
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
        return Response({"error": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND)
    
    # Get parameters
    limit = int(request.GET.get('limit', 50))
    since = request.GET.get('since')  # NEW: ISO timestamp for polling
    before = request.GET.get('before')  # NEW: For pagination
    
    messages = conversation.messages.all()
    
    # NEW: Filter by since timestamp for polling
    if since:
        from django.utils.dateparse import parse_datetime
        since_dt = parse_datetime(since)
        if since_dt:
            messages = messages.filter(created_at__gt=since_dt)
    
    # NEW: Filter by before for older messages
    if before:
        from django.utils.dateparse import parse_datetime
        before_dt = parse_datetime(before)
        if before_dt:
            messages = messages.filter(created_at__lt=before_dt)
    
    messages = messages[:limit]
    serializer = MessageSerializer(messages, many=True)
    
    # Mark messages as read
    if conversation.unread_count > 0 and not since:  # Only reset on full load
        conversation.unread_count = 0
        conversation.save()
    
    from django.utils import timezone
    
    return Response({
        "conversation": ConversationSerializer(conversation).data,
        "messages": serializer.data,
        "count": len(messages),
        "server_time": timezone.now().isoformat()  # NEW: For next poll
    })
```

---

### 3. Messaging Analytics Endpoint (MEDIUM PRIORITY)

**Why:** Dashboard needs to display message statistics per channel, response times, etc.

**File:** `messaging/views.py`

```python
# ADD THIS NEW ENDPOINT

from django.db.models import Count, Avg, Q
from django.db.models.functions import TruncDate

@api_view(['GET'])
def get_messaging_stats(request):
    """Get messaging statistics for dashboard analytics"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get connected accounts for this session
    accounts = ConnectedAccount.objects.filter(
        session_id=session_id,
        status='active'
    )
    
    # Get all conversations for these accounts
    conversations = Conversation.objects.filter(account__in=accounts)
    
    # Total conversations by platform
    conv_by_platform = conversations.values('account__platform').annotate(
        count=Count('id')
    )
    
    # Total messages by platform and direction
    messages = Message.objects.filter(conversation__account__in=accounts)
    
    msg_by_platform = messages.values('conversation__account__platform').annotate(
        total=Count('id'),
        inbound=Count('id', filter=Q(direction='inbound')),
        outbound=Count('id', filter=Q(direction='outbound')),
        ai_generated=Count('id', filter=Q(is_ai_generated=True))
    )
    
    # Average AI response latency
    avg_latency = messages.filter(
        is_ai_generated=True,
        ai_latency_ms__isnull=False
    ).aggregate(avg_latency=Avg('ai_latency_ms'))
    
    # Active conversations (with messages in last 24 hours)
    from django.utils import timezone
    from datetime import timedelta
    last_24h = timezone.now() - timedelta(hours=24)
    
    active_conversations = conversations.filter(
        last_message_at__gte=last_24h
    ).count()
    
    # Unread count
    total_unread = conversations.aggregate(
        unread=Count('id', filter=Q(unread_count__gt=0))
    )['unread']
    
    # Messages today
    today = timezone.now().date()
    messages_today = messages.filter(
        created_at__date=today
    ).count()
    
    return Response({
        "conversations": {
            "total": conversations.count(),
            "active": active_conversations,
            "unread": total_unread,
            "by_platform": {
                item['account__platform']: item['count'] 
                for item in conv_by_platform
            }
        },
        "messages": {
            "total": messages.count(),
            "today": messages_today,
            "by_platform": {
                item['conversation__account__platform']: {
                    "total": item['total'],
                    "inbound": item['inbound'],
                    "outbound": item['outbound'],
                    "ai_generated": item['ai_generated']
                }
                for item in msg_by_platform
            }
        },
        "ai_performance": {
            "avg_latency_ms": avg_latency['avg_latency'] or 0,
            "total_ai_responses": messages.filter(is_ai_generated=True).count()
        }
    })
```

**URL:** Add to `messaging/urls.py`:
```python
path('stats/', views.get_messaging_stats, name='get-messaging-stats'),
```

---

### 4. Session Initialization Endpoint (MEDIUM PRIORITY)

**Why:** Frontend needs a reliable way to initialize a session without triggering OAuth flow.

**File:** `connectors/views.py`

```python
# ADD THIS NEW ENDPOINT

@api_view(['POST'])
def init_session(request):
    """Initialize or retrieve session for frontend"""
    session_id = request.session.get('session_id')
    
    if not session_id:
        session_id = str(uuid.uuid4())
        request.session['session_id'] = session_id
        logger.info(f"Created new session: {session_id}")
        created = True
    else:
        created = False
    
    # Get connected accounts count
    accounts_count = ConnectedAccount.objects.filter(
        session_id=session_id,
        status='active'
    ).count()
    
    # Get knowledge bases count
    from knowledge.models import KnowledgeBase
    kb_count = KnowledgeBase.objects.filter(
        session_id=session_id,
        status='ready'
    ).count()
    
    return Response({
        "session_id": session_id,
        "created": created,
        "has_connected_channels": accounts_count > 0,
        "has_knowledge_base": kb_count > 0,
        "connected_channels_count": accounts_count,
        "knowledge_bases_count": kb_count
    })
```

**URL:** Add to `connectors/urls.py`:
```python
path('session/init/', views.init_session, name='init-session'),
```

---

### 5. CORS and Cookie Configuration (HIGH PRIORITY)

**Why:** Frontend at `localhost:3000` needs to communicate with backend at `localhost:8000` with session cookies.

**File:** `saigent_core/settings/base.py`

```python
# Update CORS settings for frontend integration

CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# CRITICAL: Allow credentials (cookies) for cross-origin requests
CORS_ALLOW_CREDENTIALS = True

# Session cookie settings for cross-origin
SESSION_COOKIE_SAMESITE = 'Lax'  # Or 'None' if using HTTPS
SESSION_COOKIE_SECURE = False  # Set to True in production with HTTPS
SESSION_COOKIE_HTTPONLY = True

# CSRF settings
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = False  # Set to True in production
```

**File:** `saigent_core/settings/development.py`

```python
# Add for development
CORS_ALLOW_ALL_ORIGINS = False  # Explicit about allowed origins
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
CORS_ALLOW_CREDENTIALS = True

# Relax CSRF for development API calls
CSRF_COOKIE_SAMESITE = 'Lax'
```

---

### 6. Update Message Model for Human Operator Distinction (LOW PRIORITY)

**Why:** Frontend needs to distinguish between AI responses and human operator messages from dashboard.

**File:** `messaging/models.py`

```python
class Message(models.Model):
    # ... existing fields ...
    
    # ADD: Distinguish message source
    MESSAGE_SOURCE_CHOICES = [
        ('customer', 'Customer'),      # Inbound from social media
        ('ai', 'AI'),                  # Automated AI response
        ('human', 'Human Operator'),   # Manual from dashboard
    ]
    
    source = models.CharField(
        max_length=20, 
        choices=MESSAGE_SOURCE_CHOICES, 
        default='customer'
    )
```

**Migration required:**
```bash
python manage.py makemigrations messaging
python manage.py migrate
```

**Update `send_message` view:**
```python
# In messaging/views.py send_message function

message = Message.objects.create(
    conversation=conversation,
    platform_msg_id=result.get('message_id', f"manual_{conversation.id}"),
    direction='outbound',
    content=text.strip(),
    sender_id=account.page_id,
    sender_name=account.page_name,
    is_ai_generated=False,
    source='human',  # NEW: Mark as human operator message
    raw_data=result
)
```

---

### 7. Update Serializers for Frontend Data Needs

**File:** `messaging/serializers.py`

```python
from rest_framework import serializers
from .models import Conversation, Message

class MessageSerializer(serializers.ModelSerializer):
    # Add computed fields for frontend
    message_type = serializers.SerializerMethodField()
    
    class Meta:
        model = Message
        fields = [
            'id', 'platform_msg_id', 'direction', 'content', 
            'sender_id', 'sender_name', 'is_ai_generated',
            'ai_intent', 'ai_confidence', 'ai_latency_ms',
            'rag_sources_used', 'created_at', 'message_type',
            'source'  # Add if implemented
        ]
    
    def get_message_type(self, obj):
        """Return message type for frontend styling"""
        if obj.direction == 'inbound':
            return 'customer'
        elif obj.is_ai_generated:
            return 'ai'
        else:
            return 'human'


class ConversationSerializer(serializers.ModelSerializer):
    platform = serializers.CharField(source='account.platform', read_only=True)
    page_name = serializers.CharField(source='account.page_name', read_only=True)
    last_message_preview = serializers.SerializerMethodField()
    
    class Meta:
        model = Conversation
        fields = [
            'id', 'platform_conv_id', 'participant_id', 
            'participant_name', 'participant_username',
            'last_message_at', 'unread_count', 'status',
            'created_at', 'updated_at', 'platform', 'page_name',
            'last_message_preview'
        ]
    
    def get_last_message_preview(self, obj):
        """Get preview of last message for conversation list"""
        last_msg = obj.messages.first()
        if last_msg:
            content = last_msg.content[:100]
            return content + '...' if len(last_msg.content) > 100 else content
        return None
```

---

## Implementation Priority

### Phase 1 (Before Frontend Development)
1. ✅ CORS and Cookie Configuration
2. ✅ Session Initialization Endpoint
3. ✅ Update Serializers

### Phase 2 (During Frontend Phase 3)
4. 📄 Document File Upload Endpoint
5. 📄 Document Parser Service (for PDF, DOCX, etc.)

### Phase 3 (During Frontend Phase 4)
6. 🔄 Messaging Polling Support (`since` parameter)
7. 📊 Messaging Analytics Endpoint

### Phase 4 (Polish)
8. 👤 Human Operator Message Distinction

---

## API Endpoint Summary (After Changes)

### Connectors
```
GET  /connectors/session/init/                    # NEW: Initialize session
GET  /connectors/instagram/login/                 # Redirect to OAuth
GET  /connectors/instagram/callback/              # OAuth callback
GET  /connectors/messenger/login/                 # Redirect to OAuth
GET  /connectors/messenger/callback/              # OAuth callback
GET  /connectors/accounts/                        # List connected accounts
POST /connectors/accounts/<id>/disconnect/        # Disconnect account
POST /connectors/accounts/<id>/reconnect/         # Reconnect account
```

### Messaging
```
GET  /messaging/conversations/                    # List conversations (+ since param)
GET  /messaging/conversations/<id>/messages/      # Get messages (+ since param)
POST /messaging/conversations/<id>/send/          # Send message
GET  /messaging/stats/                            # NEW: Analytics
POST /messaging/webhooks/instagram/               # Webhook
POST /messaging/webhooks/messenger/               # Webhook
```

### Knowledge
```
POST /knowledge/upload/website/                   # Upload website URL
POST /knowledge/upload/document/                  # NEW: Upload document file
GET  /knowledge/bases/                            # List knowledge bases
GET  /knowledge/bases/<id>/                       # Get KB details
DELETE /knowledge/bases/<id>/delete/              # Delete KB
POST /knowledge/test-retrieval/                   # Test RAG search
GET  /knowledge/stats/                            # KB statistics
```

---

## Testing Checklist

After implementing changes, test with these curl commands:

```bash
# 1. Initialize session
curl -X POST http://localhost:8000/connectors/session/init/ \
  -c cookies.txt -b cookies.txt

# 2. Check connected accounts
curl http://localhost:8000/connectors/accounts/ \
  -c cookies.txt -b cookies.txt

# 3. Poll conversations with since parameter
curl "http://localhost:8000/messaging/conversations/?since=2024-01-01T00:00:00Z" \
  -c cookies.txt -b cookies.txt

# 4. Get messaging stats
curl http://localhost:8000/messaging/stats/ \
  -c cookies.txt -b cookies.txt

# 5. Upload document (after implementing)
curl -X POST http://localhost:8000/knowledge/upload/document/ \
  -F "file=@test.pdf" \
  -c cookies.txt -b cookies.txt
```

---

## Notes

1. **WebSocket Future Enhancement:** Consider adding Django Channels for true real-time updates in a future iteration. For MVP, polling every 3-5 seconds is acceptable.

2. **File Storage:** For document uploads, consider using cloud storage (S3) in production. For MVP, local file storage is fine.

3. **Rate Limiting:** Consider adding rate limiting to the polling endpoints to prevent abuse.

4. **Caching:** Add Redis caching for frequently accessed data like conversation lists and stats.

