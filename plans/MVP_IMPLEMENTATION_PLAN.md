# SAIgent MVP Implementation Plan
## Complete Phase-Wise Development Guide

**Project**: Social Media Messaging Platform with RAG-based AI Auto-Responses  
**Tech Stack**: Next.js Frontend + Django Backend + PostgreSQL + RAG + LangGraph  
**Version**: 1.0  
**Last Updated**: December 10, 2025

---

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [System Architecture](#system-architecture)
3. [Database Design](#database-design)
4. [Phase-Wise Implementation](#phase-wise-implementation)
5. [API Design](#api-design)
6. [Frontend Integration](#frontend-integration)
7. [RAG Implementation](#rag-implementation)
8. [LangGraph Integration](#langgraph-integration)
9. [Deployment Strategy](#deployment-strategy)
10. [Testing Strategy](#testing-strategy)

---

## Executive Summary

### MVP User Flow
1. **Landing** → User sees 2 connectors (Instagram & Facebook Messenger)
2. **Channel Connection** → User connects channels via OAuth
3. **Page Selection** → User selects which pages to monitor
4. **Knowledge Upload** → User uploads website URL + documents
5. **Inbox** → User sees all messages with filtering by channel/page
6. **Auto-Response** → LLM uses RAG + LangGraph to respond automatically
7. **Monitoring** → User views all conversations and AI responses

### Key Features
- ✅ No login/signup (direct access for MVP)
- ✅ Instagram + Facebook Messenger integration
- ✅ Multi-page support per channel
- ✅ Real-time message viewing
- ✅ RAG-based knowledge base
- ✅ LangGraph-powered AI responses
- ✅ Full Graph API data display
- ✅ Channel & page filtering

---

## System Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                          FRONTEND (Next.js)                      │
│  ┌───────────────┐  ┌──────────────┐  ┌────────────────────┐  │
│  │  Connectors   │  │   Inbox      │  │  Knowledge Base    │  │
│  │  Page         │  │   View       │  │  Upload            │  │
│  └───────────────┘  └──────────────┘  └────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ REST API
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       BACKEND (Django)                           │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │  API Layer                                                 │ │
│  │  - OAuth Flow  - Webhooks  - Message API  - Knowledge API │ │
│  └───────────────────────────────────────────────────────────┘ │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │  Business Logic                                            │ │
│  │  - Connection Manager  - Message Handler  - RAG Service   │ │
│  └───────────────────────────────────────────────────────────┘ │
│  ┌───────────────────────────────────────────────────────────┐ │
│  │  AI Engine (LangGraph)                                     │ │
│  │  - Query Router  - RAG Retrieval  - Response Generator    │ │
│  └───────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      DATABASE (PostgreSQL)                       │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────┐│
│  │  Accounts &  │  │  Messages &  │  │  Knowledge Base       ││
│  │  Connections │  │  Conversations│  │  (RAG Vector Store)   ││
│  └──────────────┘  └──────────────┘  └───────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   META GRAPH API (External)                      │
│  - Facebook Messenger API                                        │
│  - Instagram Messaging API                                       │
│  - OAuth & Token Management                                      │
└─────────────────────────────────────────────────────────────────┘
```

### Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | Next.js 14+ | React framework with App Router |
| **UI Components** | shadcn/ui + Tailwind | Pre-built components |
| **Backend** | Django 5.0+ | REST API & Business Logic |
| **API Framework** | Django REST Framework | RESTful API endpoints |
| **Database** | PostgreSQL 15+ | Primary data store |
| **Vector DB** | pgvector | RAG embeddings |
| **AI Framework** | LangGraph | Agent orchestration |
| **LLM** | OpenAI GPT-4 | Response generation |
| **Embeddings** | text-embedding-3-small | Document embeddings |
| **Web Scraping** | BeautifulSoup4 + Scrapy | Website content extraction |
| **Background Tasks** | Celery + Redis | Async webhook processing |
| **Real-time** | Django Channels (optional) | WebSocket for live updates |

---

## Database Design

### Entity Relationship Diagram

```
┌──────────────────────┐
│  User (Optional)     │
│──────────────────────│
│  id (PK)             │
│  session_id          │  ← For MVP: just session tracking
│  created_at          │
└──────────────────────┘
           │
           │ 1:N
           ▼
┌──────────────────────┐
│  ConnectedAccount    │
│──────────────────────│
│  id (PK)             │
│  session_id (FK)     │
│  platform            │  ← 'instagram' or 'messenger'
│  page_id             │
│  page_name           │
│  access_token        │  ← Encrypted
│  token_expires_at    │
│  instagram_id        │  ← For Instagram accounts
│  instagram_username  │
│  status              │  ← 'active', 'disconnected'
│  created_at          │
│  updated_at          │
└──────────────────────┘
           │
           │ 1:N
           ▼
┌──────────────────────┐
│  Conversation        │
│──────────────────────│
│  id (PK)             │
│  account_id (FK)     │
│  platform_conv_id    │  ← ID from Meta API
│  participant_id      │
│  participant_name    │
│  participant_username│
│  last_message_at     │
│  unread_count        │
│  status              │  ← 'active', 'archived'
│  created_at          │
│  updated_at          │
└──────────────────────┘
           │
           │ 1:N
           ▼
┌──────────────────────┐
│  Message             │
│──────────────────────│
│  id (PK)             │
│  conversation_id(FK) │
│  platform_msg_id     │  ← ID from Meta API
│  direction           │  ← 'inbound', 'outbound'
│  content             │
│  sender_id           │
│  sender_name         │
│  is_ai_generated     │
│  ai_intent           │  ← Detected intent
│  ai_confidence       │
│  ai_latency_ms       │
│  rag_sources_used    │  ← JSON field
│  created_at          │
│  raw_data            │  ← JSON (full Graph API response)
└──────────────────────┘

┌──────────────────────┐
│  KnowledgeBase       │
│──────────────────────│
│  id (PK)             │
│  session_id (FK)     │
│  source_type         │  ← 'website', 'document'
│  source_url          │
│  source_title        │
│  status              │  ← 'processing', 'ready', 'failed'
│  total_chunks        │
│  created_at          │
└──────────────────────┘
           │
           │ 1:N
           ▼
┌──────────────────────┐
│  KnowledgeChunk      │
│──────────────────────│
│  id (PK)             │
│  knowledge_base_id(FK)│
│  chunk_index         │
│  content             │
│  embedding           │  ← vector(1536) with pgvector
│  content_tsv         │  ← tsvector for BM25 search
│  metadata            │  ← JSON (page title, URL, etc.)
│  created_at          │
└──────────────────────┘

┌──────────────────────┐
│  WebhookEvent        │
│──────────────────────│
│  id (PK)             │
│  platform            │
│  event_type          │
│  raw_payload         │  ← JSON
│  processed           │
│  processed_at        │
│  created_at          │
└──────────────────────┘
```

### Key Indexes

```sql
-- Performance indexes
CREATE INDEX idx_conversation_account ON conversation(account_id, last_message_at DESC);
CREATE INDEX idx_message_conversation ON message(conversation_id, created_at DESC);
CREATE INDEX idx_message_platform_id ON message(platform_msg_id);
CREATE INDEX idx_webhook_processed ON webhook_event(processed, created_at);

-- Vector search index (pgvector)
CREATE INDEX idx_knowledge_embedding ON knowledge_chunk 
USING ivfflat (embedding vector_cosine_ops) 
WITH (lists = 100);

-- Full-text search index (BM25)
CREATE INDEX idx_knowledge_tsv ON knowledge_chunk USING gin(content_tsv);
```

---

## Phase-Wise Implementation

### Phase 1: Django Backend Setup & Database (Week 1)

#### 1.1 Project Initialization
**Goal**: Set up Django project structure

**Tasks**:
```bash
# Navigate to backend folder
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend

# Create Django project
django-admin startproject saigent_core .

# Create Django apps
python manage.py startapp connectors     # OAuth & channel management
python manage.py startapp messaging      # Message handling
python manage.py startapp knowledge      # RAG & knowledge base
python manage.py startapp ai_engine      # LangGraph integration
```

**File Structure**:
```
saigent-backend/
├── saigent_core/           # Main project
│   ├── settings/
│   │   ├── base.py         # Base settings
│   │   ├── development.py  # Dev settings
│   │   └── production.py   # Prod settings
│   ├── urls.py
│   └── wsgi.py
├── connectors/             # OAuth & Channels
│   ├── models.py
│   ├── views.py
│   ├── serializers.py
│   └── services/
│       ├── instagram_service.py
│       └── messenger_service.py
├── messaging/              # Messages
│   ├── models.py
│   ├── views.py
│   ├── webhooks.py
│   └── tasks.py
├── knowledge/              # RAG
│   ├── models.py
│   ├── views.py
│   ├── services/
│   │   ├── scraper.py
│   │   ├── embedder.py
│   │   └── retriever.py
├── ai_engine/              # LangGraph
│   ├── agents/
│   │   ├── router.py
│   │   ├── rag_agent.py
│   │   └── response_generator.py
│   └── prompts/
│       └── system_prompts.py
├── requirements.txt
└── .env.example
```

#### 1.2 Database Setup
**Goal**: Configure PostgreSQL with pgvector

**requirements.txt**:
```txt
Django==5.0.1
djangorestframework==3.14.0
psycopg2-binary==2.9.9
pgvector==0.2.4
python-decouple==3.8
requests==2.31.0
celery==5.3.4
redis==5.0.1
langchain==0.1.0
langgraph==0.0.20
openai==1.6.1
beautifulsoup4==4.12.2
scrapy==2.11.0
pydantic==2.5.3
django-cors-headers==4.3.1
cryptography==41.0.7  # For token encryption
```

**Database Migration**:
```sql
-- Run as postgres user
CREATE DATABASE saigent_db;
CREATE USER saigent_user WITH PASSWORD 'your_secure_password';
GRANT ALL PRIVILEGES ON DATABASE saigent_db TO saigent_user;

-- Enable pgvector extension
\c saigent_db
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- For text similarity
```

**Django settings/base.py**:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': config('DB_NAME', default='saigent_db'),
        'USER': config('DB_USER', default='saigent_user'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST': config('DB_HOST', default='localhost'),
        'PORT': config('DB_PORT', default='5432'),
    }
}
```

#### 1.3 Models Implementation
**Goal**: Create all Django models

**connectors/models.py**:
```python
from django.db import models
from cryptography.fernet import Fernet
from django.conf import settings

class ConnectedAccount(models.Model):
    PLATFORM_CHOICES = [
        ('instagram', 'Instagram'),
        ('messenger', 'Facebook Messenger'),
    ]
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('disconnected', 'Disconnected'),
        ('error', 'Error'),
    ]
    
    id = models.AutoField(primary_key=True)
    session_id = models.CharField(max_length=255, db_index=True)
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    page_id = models.CharField(max_length=255)
    page_name = models.CharField(max_length=255)
    access_token_encrypted = models.BinaryField()
    token_expires_at = models.DateTimeField(null=True)
    instagram_id = models.CharField(max_length=255, null=True, blank=True)
    instagram_username = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'connected_accounts'
        indexes = [
            models.Index(fields=['session_id', 'platform']),
            models.Index(fields=['page_id']),
        ]
    
    def set_access_token(self, token):
        """Encrypt and store access token"""
        f = Fernet(settings.ENCRYPTION_KEY)
        self.access_token_encrypted = f.encrypt(token.encode())
    
    def get_access_token(self):
        """Decrypt and return access token"""
        f = Fernet(settings.ENCRYPTION_KEY)
        return f.decrypt(self.access_token_encrypted).decode()
```

**messaging/models.py**:
```python
from django.db import models
from django.contrib.postgres.fields import JSONField

class Conversation(models.Model):
    id = models.AutoField(primary_key=True)
    account = models.ForeignKey('connectors.ConnectedAccount', on_delete=models.CASCADE)
    platform_conv_id = models.CharField(max_length=255, unique=True)
    participant_id = models.CharField(max_length=255)
    participant_name = models.CharField(max_length=255)
    participant_username = models.CharField(max_length=255, null=True, blank=True)
    last_message_at = models.DateTimeField()
    unread_count = models.IntegerField(default=0)
    status = models.CharField(max_length=20, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'conversations'
        indexes = [
            models.Index(fields=['account', '-last_message_at']),
        ]

class Message(models.Model):
    DIRECTION_CHOICES = [
        ('inbound', 'Inbound'),
        ('outbound', 'Outbound'),
    ]
    
    id = models.AutoField(primary_key=True)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    platform_msg_id = models.CharField(max_length=255, unique=True)
    direction = models.CharField(max_length=10, choices=DIRECTION_CHOICES)
    content = models.TextField()
    sender_id = models.CharField(max_length=255)
    sender_name = models.CharField(max_length=255)
    is_ai_generated = models.BooleanField(default=False)
    ai_intent = models.CharField(max_length=100, null=True, blank=True)
    ai_confidence = models.FloatField(null=True, blank=True)
    ai_latency_ms = models.IntegerField(null=True, blank=True)
    rag_sources_used = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    raw_data = models.JSONField(null=True, blank=True)
    
    class Meta:
        db_table = 'messages'
        indexes = [
            models.Index(fields=['conversation', '-created_at']),
            models.Index(fields=['platform_msg_id']),
        ]
```

**knowledge/models.py**:
```python
from django.db import models
from pgvector.django import VectorField

class KnowledgeBase(models.Model):
    SOURCE_TYPES = [
        ('website', 'Website'),
        ('document', 'Document'),
    ]
    STATUS_CHOICES = [
        ('processing', 'Processing'),
        ('ready', 'Ready'),
        ('failed', 'Failed'),
    ]
    
    id = models.AutoField(primary_key=True)
    session_id = models.CharField(max_length=255, db_index=True)
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES)
    source_url = models.URLField(null=True, blank=True)
    source_title = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='processing')
    total_chunks = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'knowledge_base'

class KnowledgeChunk(models.Model):
    id = models.AutoField(primary_key=True)
    knowledge_base = models.ForeignKey(KnowledgeBase, on_delete=models.CASCADE)
    chunk_index = models.IntegerField()
    content = models.TextField()
    embedding = VectorField(dimensions=1536)  # OpenAI embedding dimension
    content_tsv = models.TextField(null=True)  # For BM25 search
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'knowledge_chunks'
        indexes = [
            models.Index(fields=['knowledge_base', 'chunk_index']),
        ]
```

**Run Migrations**:
```bash
python manage.py makemigrations
python manage.py migrate
```

---

### Phase 2: OAuth & Channel Connection (Week 1-2)

#### 2.1 Leverage Existing Flask Code
**Goal**: Migrate OAuth logic from test_insta.py and testing_login.py to Django

**Key Logic to Extract**:
1. **OAuth Flow** (from both files):
   - Authorization URL generation
   - Callback handling
   - Token exchange
   - Page & Instagram account fetching

2. **Session Management**:
   - Convert Flask SESSION to Django session framework
   - Store connected accounts in database

**Implementation**:

**connectors/services/instagram_service.py**:
```python
import requests
import urllib.parse
from django.conf import settings

class InstagramService:
    GRAPH_VERSION = "v21.0"
    GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
    
    SCOPES = [
        "pages_show_list",
        "pages_read_engagement",
        "pages_manage_metadata",
        "pages_messaging",
        "instagram_basic",
        "instagram_manage_messages",
        "business_management",
    ]
    
    def __init__(self):
        self.app_id = settings.FB_APP_ID
        self.app_secret = settings.FB_APP_SECRET
        self.redirect_uri = settings.FB_REDIRECT_URI
    
    def get_auth_url(self, state):
        """Generate Instagram OAuth URL"""
        scope_str = ",".join(self.SCOPES)
        params = {
            "client_id": self.app_id,
            "redirect_uri": self.redirect_uri,
            "scope": scope_str,
            "response_type": "code",
            "state": state,
        }
        return f"https://www.facebook.com/{self.GRAPH_VERSION}/dialog/oauth?" + urllib.parse.urlencode(params)
    
    def exchange_code_for_token(self, code):
        """Exchange authorization code for access token"""
        response = requests.get(
            f"{self.GRAPH_BASE}/oauth/access_token",
            params={
                "client_id": self.app_id,
                "client_secret": self.app_secret,
                "redirect_uri": self.redirect_uri,
                "code": code,
            },
            timeout=10,
        )
        
        if response.status_code != 200:
            raise Exception(f"Token exchange failed: {response.text}")
        
        return response.json()
    
    def get_user_pages(self, access_token):
        """Fetch user's Facebook pages with Instagram accounts"""
        response = requests.get(
            f"{self.GRAPH_BASE}/me/accounts",
            params={
                "access_token": access_token,
                "fields": "id,name,access_token,instagram_business_account{id,username}",
            },
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("data", [])
    
    def get_instagram_conversations(self, page_id, page_token):
        """Fetch Instagram conversations for a page"""
        response = requests.get(
            f"{self.GRAPH_BASE}/{page_id}/conversations",
            params={
                "access_token": page_token,
                "platform": "instagram",
                "limit": 50,
                "fields": "id,updated_time,participants{id,name,username}",
            },
            timeout=10,
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to fetch conversations: {response.text}")
        
        return response.json().get("data", [])
    
    def get_conversation_messages(self, conversation_id, page_token):
        """Fetch messages for a conversation"""
        response = requests.get(
            f"{self.GRAPH_BASE}/{conversation_id}/messages",
            params={
                "access_token": page_token,
                "limit": 50,
                "fields": "id,message,from{id,name,username},created_time",
            },
            timeout=10,
        )
        
        if response.status_code == 200:
            return response.json().get("data", [])
        return []
    
    def send_message(self, page_id, recipient_id, text, page_token):
        """Send Instagram message"""
        url = f"{self.GRAPH_BASE}/{page_id}/messages"
        payload = {
            "recipient": {"id": recipient_id},
            "message": {"text": text},
            "messaging_type": "RESPONSE",
        }
        
        response = requests.post(
            url, 
            params={"access_token": page_token}, 
            json=payload, 
            timeout=10
        )
        
        # Handle 24-hour window error with HUMAN_AGENT tag
        if not response.ok:
            resp_json = response.json()
            error_code = resp_json.get("error", {}).get("code")
            
            if error_code == 10:  # Outside messaging window
                payload_tag = {
                    "recipient": {"id": recipient_id},
                    "message": {"text": text},
                    "messaging_type": "MESSAGE_TAG",
                    "tag": "HUMAN_AGENT",
                }
                
                response = requests.post(
                    url, 
                    params={"access_token": page_token}, 
                    json=payload_tag, 
                    timeout=10
                )
        
        return response.json()
```

**connectors/services/messenger_service.py**:
```python
import requests
from django.conf import settings

class MessengerService:
    GRAPH_VERSION = "v21.0"
    GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
    
    def __init__(self):
        self.app_id = settings.FB_APP_ID
        self.app_secret = settings.FB_APP_SECRET
    
    def get_conversations(self, page_id, page_token):
        """Fetch Messenger conversations"""
        response = requests.get(
            f"{self.GRAPH_BASE}/{page_id}/conversations",
            params={
                "access_token": page_token,
                "limit": 50,
                "fields": "id,updated_time,participants",
            },
            timeout=10,
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to fetch conversations: {response.text}")
        
        return response.json().get("data", [])
    
    def get_conversation_messages(self, conversation_id, page_token):
        """Fetch messages for a conversation"""
        response = requests.get(
            f"{self.GRAPH_BASE}/{conversation_id}/messages",
            params={
                "access_token": page_token,
                "limit": 50,
                "fields": "id,message,from,created_time",
            },
            timeout=10,
        )
        
        if response.status_code == 200:
            return response.json().get("data", [])
        return []
    
    def send_message(self, page_token, recipient_id, text):
        """Send Messenger message"""
        url = f"{self.GRAPH_BASE}/me/messages"
        payload = {
            "messaging_type": "RESPONSE",
            "recipient": {"id": recipient_id},
            "message": {"text": text},
        }
        
        response = requests.post(
            url, 
            params={"access_token": page_token}, 
            json=payload, 
            timeout=10
        )
        
        # Handle 24-hour window error
        if not response.ok:
            resp_json = response.json()
            error_code = resp_json.get("error", {}).get("code")
            
            if error_code == 10:  # Outside messaging window
                payload_tag = {
                    "messaging_type": "MESSAGE_TAG",
                    "tag": "HUMAN_AGENT",
                    "recipient": {"id": recipient_id},
                    "message": {"text": text},
                }
                
                response = requests.post(
                    url, 
                    params={"access_token": page_token}, 
                    json=payload_tag, 
                    timeout=10
                )
        
        return response.json()
```

#### 2.2 Django Views for OAuth
**connectors/views.py**:
```python
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import redirect
from django.conf import settings
from .services.instagram_service import InstagramService
from .models import ConnectedAccount
import uuid

@api_view(['GET'])
def instagram_login(request):
    """Initiate Instagram OAuth flow"""
    session_id = request.session.get('session_id')
    if not session_id:
        session_id = str(uuid.uuid4())
        request.session['session_id'] = session_id
    
    state = f"instagram_{session_id}"
    instagram_service = InstagramService()
    auth_url = instagram_service.get_auth_url(state)
    
    return redirect(auth_url)

@api_view(['GET'])
def instagram_callback(request):
    """Handle Instagram OAuth callback"""
    code = request.GET.get('code')
    error = request.GET.get('error')
    
    if error:
        return Response(
            {"error": error, "description": request.GET.get('error_description')},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if not code:
        return Response({"error": "No authorization code"}, status=status.HTTP_400_BAD_REQUEST)
    
    instagram_service = InstagramService()
    
    try:
        # Exchange code for token
        token_data = instagram_service.exchange_code_for_token(code)
        user_token = token_data.get('access_token')
        
        # Get pages with Instagram accounts
        pages = instagram_service.get_user_pages(user_token)
        
        session_id = request.session.get('session_id')
        saved_accounts = []
        
        # Save each Instagram account
        for page in pages:
            ig_account = page.get('instagram_business_account')
            if not ig_account:
                continue
            
            account, created = ConnectedAccount.objects.update_or_create(
                page_id=page['id'],
                platform='instagram',
                defaults={
                    'session_id': session_id,
                    'page_name': page['name'],
                    'instagram_id': ig_account['id'],
                    'instagram_username': ig_account.get('username'),
                    'status': 'active',
                }
            )
            account.set_access_token(page['access_token'])
            account.save()
            
            saved_accounts.append({
                'id': account.id,
                'page_name': page['name'],
                'instagram_username': ig_account.get('username'),
            })
        
        # Redirect to frontend with success
        frontend_url = f"{settings.FRONTEND_URL}/dashboard/connectors?instagram_connected=true"
        return redirect(frontend_url)
        
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def messenger_login(request):
    """Initiate Messenger OAuth flow (similar to Instagram)"""
    # Implementation similar to instagram_login
    pass

@api_view(['GET'])
def messenger_callback(request):
    """Handle Messenger OAuth callback (similar to Instagram)"""
    # Implementation similar to instagram_callback
    pass

@api_view(['GET'])
def get_connected_accounts(request):
    """Get all connected accounts for current session"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"accounts": []})
    
    accounts = ConnectedAccount.objects.filter(
        session_id=session_id,
        status='active'
    ).values(
        'id', 'platform', 'page_name', 'instagram_username', 'created_at'
    )
    
    return Response({"accounts": list(accounts)})

@api_view(['POST'])
def disconnect_account(request, account_id):
    """Disconnect a channel"""
    session_id = request.session.get('session_id')
    
    try:
        account = ConnectedAccount.objects.get(
            id=account_id,
            session_id=session_id
        )
        account.status = 'disconnected'
        account.save()
        
        return Response({"message": "Account disconnected successfully"})
    except ConnectedAccount.DoesNotExist:
        return Response({"error": "Account not found"}, status=status.HTTP_404_NOT_FOUND)
```

**connectors/urls.py**:
```python
from django.urls import path
from . import views

urlpatterns = [
    path('instagram/login/', views.instagram_login, name='instagram-login'),
    path('instagram/callback/', views.instagram_callback, name='instagram-callback'),
    path('messenger/login/', views.messenger_login, name='messenger-login'),
    path('messenger/callback/', views.messenger_callback, name='messenger-callback'),
    path('accounts/', views.get_connected_accounts, name='get-connected-accounts'),
    path('accounts/<int:account_id>/disconnect/', views.disconnect_account, name='disconnect-account'),
]
```

---

### Phase 3: Webhook Implementation (Week 2)

#### 3.1 Webhook Handlers
**Goal**: Handle real-time messages from Meta

**messaging/webhooks.py**:
```python
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.views.decorators.csrf import csrf_exempt
from .tasks import process_instagram_message, process_messenger_message
import logging

logger = logging.getLogger(__name__)

@csrf_exempt
@api_view(['GET', 'POST'])
def instagram_webhook(request):
    """Handle Instagram webhook verification and events"""
    if request.method == 'GET':
        # Webhook verification
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')
        
        if mode == 'subscribe' and token == settings.WEBHOOK_VERIFY_TOKEN:
            logger.info("Instagram webhook verified")
            return Response(challenge, content_type='text/plain')
        else:
            logger.warning(f"Instagram webhook verification failed: mode={mode}, token={token}")
            return Response("Verification failed", status=403)
    
    elif request.method == 'POST':
        # Handle webhook event
        data = request.data
        logger.info(f"Instagram webhook received: {data}")
        
        if data.get('object') == 'instagram':
            entries = data.get('entry', [])
            for entry in entries:
                messaging = entry.get('messaging', [])
                for event in messaging:
                    # Process message asynchronously with Celery
                    process_instagram_message.delay(event)
        
        return Response("EVENT_RECEIVED", status=200)

@csrf_exempt
@api_view(['GET', 'POST'])
def messenger_webhook(request):
    """Handle Messenger webhook verification and events"""
    if request.method == 'GET':
        # Webhook verification
        mode = request.GET.get('hub.mode')
        token = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')
        
        if mode == 'subscribe' and token == settings.WEBHOOK_VERIFY_TOKEN:
            logger.info("Messenger webhook verified")
            return Response(challenge, content_type='text/plain')
        else:
            logger.warning(f"Messenger webhook verification failed")
            return Response("Verification failed", status=403)
    
    elif request.method == 'POST':
        # Handle webhook event
        data = request.data
        logger.info(f"Messenger webhook received: {data}")
        
        if data.get('object') == 'page':
            entries = data.get('entry', [])
            for entry in entries:
                messaging = entry.get('messaging', [])
                for event in messaging:
                    # Process message asynchronously with Celery
                    process_messenger_message.delay(event)
        
        return Response("EVENT_RECEIVED", status=200)
```

#### 3.2 Celery Tasks for Async Processing
**messaging/tasks.py**:
```python
from celery import shared_task
from .models import Conversation, Message
from connectors.models import ConnectedAccount
from ai_engine.agents.response_generator import ResponseGenerator
import logging

logger = logging.getLogger(__name__)

@shared_task
def process_instagram_message(event):
    """Process Instagram message event"""
    try:
        sender_id = event.get('sender', {}).get('id')
        message_data = event.get('message', {})
        message_text = message_data.get('text')
        message_id = message_data.get('mid')
        
        if not message_text:
            logger.info(f"Skipping non-text Instagram message: {message_id}")
            return
        
        # Find conversation and account
        # ... (implementation to save message and trigger AI response)
        
        # Trigger AI response
        generate_ai_response.delay(conversation_id=conv.id, message_id=message_id)
        
    except Exception as e:
        logger.error(f"Error processing Instagram message: {e}", exc_info=True)

@shared_task
def process_messenger_message(event):
    """Process Messenger message event"""
    # Similar implementation to process_instagram_message
    pass

@shared_task
def generate_ai_response(conversation_id, message_id):
    """Generate and send AI response using RAG + LangGraph"""
    try:
        message = Message.objects.get(id=message_id)
        conversation = Conversation.objects.get(id=conversation_id)
        
        # Generate response using LangGraph agent
        response_generator = ResponseGenerator()
        ai_response = response_generator.generate(
            message_text=message.content,
            conversation_history=conversation.messages.all()[:10],
            session_id=conversation.account.session_id
        )
        
        # Send response via appropriate service
        if conversation.account.platform == 'instagram':
            from connectors.services.instagram_service import InstagramService
            service = InstagramService()
            result = service.send_message(
                page_id=conversation.account.page_id,
                recipient_id=conversation.participant_id,
                text=ai_response['text'],
                page_token=conversation.account.get_access_token()
            )
        else:
            from connectors.services.messenger_service import MessengerService
            service = MessengerService()
            result = service.send_message(
                page_token=conversation.account.get_access_token(),
                recipient_id=conversation.participant_id,
                text=ai_response['text']
            )
        
        # Save AI response to database
        Message.objects.create(
            conversation=conversation,
            platform_msg_id=result.get('message_id'),
            direction='outbound',
            content=ai_response['text'],
            sender_id=conversation.account.page_id,
            sender_name=conversation.account.page_name,
            is_ai_generated=True,
            ai_intent=ai_response.get('intent'),
            ai_confidence=ai_response.get('confidence'),
            ai_latency_ms=ai_response.get('latency_ms'),
            rag_sources_used=ai_response.get('sources'),
            raw_data=result
        )
        
        logger.info(f"AI response sent successfully for message {message_id}")
        
    except Exception as e:
        logger.error(f"Error generating AI response: {e}", exc_info=True)
```

#### 3.3 Celery Configuration
**saigent_core/celery.py**:
```python
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'saigent_core.settings.development')

app = Celery('saigent')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
```

**settings/base.py**:
```python
# Celery Configuration
CELERY_BROKER_URL = 'redis://localhost:6379/0'
CELERY_RESULT_BACKEND = 'redis://localhost:6379/0'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'
```

---

### Phase 4: RAG Implementation (Week 3)

#### 4.1 Website Scraping & Document Processing
**knowledge/services/scraper.py**:
```python
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import logging

logger = logging.getLogger(__name__)

class WebsiteScraper:
    def __init__(self, base_url, max_pages=50):
        self.base_url = base_url
        self.max_pages = max_pages
        self.visited_urls = set()
        self.domain = urlparse(base_url).netloc
    
    def scrape(self):
        """Scrape website and return pages"""
        pages = []
        to_visit = [self.base_url]
        
        while to_visit and len(pages) < self.max_pages:
            url = to_visit.pop(0)
            
            if url in self.visited_urls:
                continue
            
            try:
                page_data = self._scrape_page(url)
                if page_data:
                    pages.append(page_data)
                    
                    # Add internal links to queue
                    for link in page_data.get('links', []):
                        if link not in self.visited_urls and len(pages) < self.max_pages:
                            to_visit.append(link)
                
                self.visited_urls.add(url)
                
            except Exception as e:
                logger.error(f"Error scraping {url}: {e}")
        
        return pages
    
    def _scrape_page(self, url):
        """Scrape a single page"""
        try:
            response = requests.get(url, timeout=10, headers={
                'User-Agent': 'Mozilla/5.0 (compatible; SAIgentBot/1.0)'
            })
            
            if response.status_code != 200:
                return None
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove script and style elements
            for element in soup(['script', 'style', 'nav', 'footer', 'header']):
                element.decompose()
            
            # Extract text content
            text = soup.get_text(separator=' ', strip=True)
            
            # Extract title
            title = soup.find('title')
            title_text = title.get_text().strip() if title else url
            
            # Extract internal links
            links = []
            for link in soup.find_all('a', href=True):
                href = urljoin(url, link['href'])
                if urlparse(href).netloc == self.domain:
                    links.append(href)
            
            return {
                'url': url,
                'title': title_text,
                'content': text,
                'links': list(set(links))
            }
            
        except Exception as e:
            logger.error(f"Error scraping page {url}: {e}")
            return None
```

#### 4.2 Text Chunking & Embedding
**knowledge/services/embedder.py**:
```python
from openai import OpenAI
from django.conf import settings
import tiktoken
import logging

logger = logging.getLogger(__name__)

class TextEmbedder:
    def __init__(self):
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.encoding = tiktoken.encoding_for_model("text-embedding-3-small")
        self.chunk_size = 512  # tokens
        self.chunk_overlap = 50  # tokens
    
    def chunk_text(self, text, metadata=None):
        """Split text into chunks with overlap"""
        tokens = self.encoding.encode(text)
        chunks = []
        
        start = 0
        while start < len(tokens):
            end = start + self.chunk_size
            chunk_tokens = tokens[start:end]
            chunk_text = self.encoding.decode(chunk_tokens)
            
            chunks.append({
                'text': chunk_text,
                'metadata': metadata or {},
                'token_count': len(chunk_tokens)
            })
            
            start += self.chunk_size - self.chunk_overlap
        
        return chunks
    
    def embed_chunks(self, chunks):
        """Generate embeddings for chunks"""
        texts = [chunk['text'] for chunk in chunks]
        
        try:
            response = self.client.embeddings.create(
                model="text-embedding-3-small",
                input=texts
            )
            
            for i, embedding_data in enumerate(response.data):
                chunks[i]['embedding'] = embedding_data.embedding
            
            return chunks
            
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise
    
    def embed_text(self, text):
        """Generate embedding for a single text"""
        try:
            response = self.client.embeddings.create(
                model="text-embedding-3-small",
                input=[text]
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise
```

#### 4.3 RAG Retriever
**knowledge/services/retriever.py**:
```python
from django.db.models import Q
from knowledge.models import KnowledgeChunk
from .embedder import TextEmbedder
import logging

logger = logging.getLogger(__name__)

class RAGRetriever:
    def __init__(self, session_id):
        self.session_id = session_id
        self.embedder = TextEmbedder()
    
    def retrieve(self, query, top_k=5):
        """Retrieve relevant chunks using hybrid search"""
        try:
            # Generate query embedding
            query_embedding = self.embedder.embed_text(query)
            
            # Vector similarity search using pgvector
            chunks = KnowledgeChunk.objects.filter(
                knowledge_base__session_id=self.session_id,
                knowledge_base__status='ready'
            ).annotate(
                similarity=1 - (
                    KnowledgeChunk.objects.extra(
                        select={'distance': 'embedding <=> %s'},
                        select_params=[query_embedding]
                    ).values('distance')
                )
            ).order_by('-similarity')[:top_k]
            
            results = []
            for chunk in chunks:
                results.append({
                    'content': chunk.content,
                    'metadata': chunk.metadata,
                    'similarity': chunk.similarity,
                    'source_url': chunk.knowledge_base.source_url,
                    'source_title': chunk.knowledge_base.source_title,
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Error retrieving chunks: {e}")
            return []
    
    def retrieve_hybrid(self, query, top_k=5):
        """Hybrid retrieval: Vector + BM25"""
        # Vector search
        vector_results = self.retrieve(query, top_k=top_k * 2)
        
        # BM25 keyword search (simplified - use PostgreSQL full-text search)
        # ... implementation
        
        # Merge results with RRF (Reciprocal Rank Fusion)
        # ... implementation
        
        return vector_results[:top_k]
```

#### 4.4 Knowledge Upload API
**knowledge/views.py**:
```python
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import KnowledgeBase, KnowledgeChunk
from .services.scraper import WebsiteScraper
from .services.embedder import TextEmbedder
from .tasks import process_website_upload
import logging

logger = logging.getLogger(__name__)

@api_view(['POST'])
def upload_website(request):
    """Upload website URL for RAG"""
    session_id = request.session.get('session_id')
    url = request.data.get('url')
    
    if not url:
        return Response({"error": "URL is required"}, status=status.HTTP_400_BAD_REQUEST)
    
    # Create knowledge base entry
    kb = KnowledgeBase.objects.create(
        session_id=session_id,
        source_type='website',
        source_url=url,
        source_title=url,
        status='processing'
    )
    
    # Process website asynchronously
    process_website_upload.delay(kb.id, url)
    
    return Response({
        "knowledge_base_id": kb.id,
        "status": "processing",
        "message": "Website is being processed"
    }, status=status.HTTP_202_ACCEPTED)

@api_view(['GET'])
def get_knowledge_bases(request):
    """Get all knowledge bases for session"""
    session_id = request.session.get('session_id')
    
    kbs = KnowledgeBase.objects.filter(
        session_id=session_id
    ).values('id', 'source_type', 'source_url', 'source_title', 'status', 'total_chunks', 'created_at')
    
    return Response({"knowledge_bases": list(kbs)})

@api_view(['DELETE'])
def delete_knowledge_base(request, kb_id):
    """Delete a knowledge base"""
    session_id = request.session.get('session_id')
    
    try:
        kb = KnowledgeBase.objects.get(id=kb_id, session_id=session_id)
        kb.delete()
        return Response({"message": "Knowledge base deleted"})
    except KnowledgeBase.DoesNotExist:
        return Response({"error": "Knowledge base not found"}, status=status.HTTP_404_NOT_FOUND)
```

**knowledge/tasks.py**:
```python
from celery import shared_task
from .models import KnowledgeBase, KnowledgeChunk
from .services.scraper import WebsiteScraper
from .services.embedder import TextEmbedder
import logging

logger = logging.getLogger(__name__)

@shared_task
def process_website_upload(kb_id, url):
    """Process website scraping and embedding"""
    try:
        kb = KnowledgeBase.objects.get(id=kb_id)
        
        # Scrape website
        scraper = WebsiteScraper(url, max_pages=50)
        pages = scraper.scrape()
        
        logger.info(f"Scraped {len(pages)} pages from {url}")
        
        # Process each page
        embedder = TextEmbedder()
        total_chunks = 0
        
        for page in pages:
            # Chunk text
            chunks = embedder.chunk_text(
                page['content'],
                metadata={
                    'url': page['url'],
                    'title': page['title']
                }
            )
            
            # Generate embeddings
            chunks_with_embeddings = embedder.embed_chunks(chunks)
            
            # Save to database
            for idx, chunk in enumerate(chunks_with_embeddings):
                KnowledgeChunk.objects.create(
                    knowledge_base=kb,
                    chunk_index=total_chunks + idx,
                    content=chunk['text'],
                    embedding=chunk['embedding'],
                    metadata=chunk['metadata']
                )
            
            total_chunks += len(chunks)
        
        # Update knowledge base status
        kb.status = 'ready'
        kb.total_chunks = total_chunks
        kb.save()
        
        logger.info(f"Successfully processed {total_chunks} chunks for KB {kb_id}")
        
    except Exception as e:
        logger.error(f"Error processing website {url}: {e}", exc_info=True)
        kb = KnowledgeBase.objects.get(id=kb_id)
        kb.status = 'failed'
        kb.save()
```

---

### Phase 5: LangGraph AI Engine (Week 3-4)

#### 5.1 System Prompts
**ai_engine/prompts/system_prompts.py**:
```python
SYSTEM_PROMPT = """You are a helpful AI customer service assistant for {business_name}. 

Your role is to:
1. Answer customer questions accurately based on the provided knowledge base
2. Be friendly, professional, and empathetic
3. Provide relevant information from the knowledge base when available
4. If you don't have information, politely let the customer know
5. Always prioritize customer satisfaction

Guidelines:
- Use the provided context to answer questions
- Cite sources when appropriate
- Keep responses concise but complete
- Use a conversational tone
- If the customer needs human assistance, acknowledge and escalate

Current conversation platform: {platform}
"""

RAG_PROMPT = """Given the following context from the knowledge base and the customer's question, provide a helpful response.

Context:
{context}

Customer Question: {query}

Provide a clear, accurate response based on the context. If the context doesn't contain relevant information, say so politely.

Response:"""
```

#### 5.2 LangGraph Agent
**ai_engine/agents/response_generator.py**:
```python
from langgraph.graph import Graph, END
from langchain.chat_models import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from knowledge.services.retriever import RAGRetriever
from ..prompts.system_prompts import SYSTEM_PROMPT, RAG_PROMPT
import time
import logging

logger = logging.getLogger(__name__)

class ResponseGenerator:
    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-4",
            temperature=0.7,
            max_tokens=500
        )
    
    def generate(self, message_text, conversation_history, session_id):
        """Generate AI response using LangGraph"""
        start_time = time.time()
        
        # Build conversation context
        context = self._build_context(conversation_history)
        
        # Retrieve relevant knowledge
        retriever = RAGRetriever(session_id)
        rag_results = retriever.retrieve(message_text, top_k=5)
        
        # Build RAG context
        rag_context = "\n\n".join([
            f"Source: {r['source_title']}\n{r['content']}"
            for r in rag_results
        ])
        
        # Generate response
        prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT.format(
                business_name="Your Business",
                platform="Instagram/Messenger"
            )),
            ("human", RAG_PROMPT.format(
                context=rag_context,
                query=message_text
            ))
        ])
        
        response = self.llm.invoke(prompt.format_messages())
        
        latency_ms = int((time.time() - start_time) * 1000)
        
        return {
            'text': response.content,
            'intent': self._detect_intent(message_text),
            'confidence': 0.95,  # Placeholder
            'latency_ms': latency_ms,
            'sources': [
                {
                    'title': r['source_title'],
                    'url': r['source_url'],
                    'similarity': r['similarity']
                }
                for r in rag_results[:3]
            ]
        }
    
    def _build_context(self, messages):
        """Build conversation context"""
        context = []
        for msg in messages:
            role = "Customer" if msg.direction == "inbound" else "Assistant"
            context.append(f"{role}: {msg.content}")
        return "\n".join(context[-10:])  # Last 10 messages
    
    def _detect_intent(self, text):
        """Simple intent detection"""
        text_lower = text.lower()
        
        if any(word in text_lower for word in ['price', 'cost', 'how much']):
            return 'pricing_inquiry'
        elif any(word in text_lower for word in ['help', 'support', 'issue', 'problem']):
            return 'support_request'
        elif any(word in text_lower for word in ['buy', 'purchase', 'order']):
            return 'purchase_intent'
        else:
            return 'general_inquiry'
```

---

### Phase 6: Frontend Integration (Week 4)

#### 6.1 Update Next.js Frontend

**Environment Variables (.env.local)**:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

**lib/api.ts** (API client):
```typescript
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export async function connectInstagram() {
  window.location.href = `${API_URL}/connectors/instagram/login/`
}

export async function connectMessenger() {
  window.location.href = `${API_URL}/connectors/messenger/login/`
}

export async function getConnectedAccounts() {
  const response = await fetch(`${API_URL}/connectors/accounts/`, {
    credentials: 'include', // Include session cookies
  })
  return response.json()
}

export async function getConversations(accountId: string) {
  const response = await fetch(`${API_URL}/messaging/conversations/?account_id=${accountId}`, {
    credentials: 'include',
  })
  return response.json()
}

export async function getMessages(conversationId: string) {
  const response = await fetch(`${API_URL}/messaging/messages/?conversation_id=${conversationId}`, {
    credentials: 'include',
  })
  return response.json()
}

export async function uploadWebsite(url: string) {
  const response = await fetch(`${API_URL}/knowledge/upload/website/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ url }),
  })
  return response.json()
}

export async function getKnowledgeBases() {
  const response = await fetch(`${API_URL}/knowledge/bases/`, {
    credentials: 'include',
  })
  return response.json()
}
```

**Update Connectors Page**:
```typescript
// app/dashboard/connectors/page.tsx
"use client"

import { useState, useEffect } from "react"
import { connectInstagram, connectMessenger, getConnectedAccounts } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"

export default function ConnectorsPage() {
  const [accounts, setAccounts] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadAccounts()
  }, [])

  async function loadAccounts() {
    try {
      const data = await getConnectedAccounts()
      setAccounts(data.accounts)
    } catch (error) {
      console.error('Error loading accounts:', error)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Connect Channels</h1>
      
      <div className="grid gap-4 md:grid-cols-2">
        <Card className="p-6">
          <h3 className="font-semibold mb-4">Instagram Business</h3>
          <Button onClick={connectInstagram}>
            Connect Instagram
          </Button>
        </Card>
        
        <Card className="p-6">
          <h3 className="font-semibold mb-4">Facebook Messenger</h3>
          <Button onClick={connectMessenger}>
            Connect Messenger
          </Button>
        </Card>
      </div>

      {accounts.length > 0 && (
        <div>
          <h2 className="text-xl font-semibold mb-4">Connected Accounts</h2>
          {accounts.map((account) => (
            <Card key={account.id} className="p-4 mb-2">
              <p><strong>{account.platform}</strong>: {account.page_name}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
```

**Update Inbox Page**:
```typescript
// app/dashboard/inbox/page.tsx
"use client"

import { useState, useEffect } from "react"
import { getConnectedAccounts, getConversations, getMessages } from "@/lib/api"
// ... rest of the implementation
```

**Update Knowledge Page**:
```typescript
// app/dashboard/knowledge/page.tsx
"use client"

import { useState } from "react"
import { uploadWebsite, getKnowledgeBases } from "@/lib/api"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

export default function KnowledgePage() {
  const [url, setUrl] = useState("")
  const [loading, setLoading] = useState(false)

  async function handleUpload() {
    setLoading(true)
    try {
      await uploadWebsite(url)
      alert("Website is being processed!")
      setUrl("")
    } catch (error) {
      alert("Error uploading website")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Knowledge Base</h1>
      
      <Card className="p-6">
        <h3 className="font-semibold mb-4">Upload Website</h3>
        <div className="flex gap-2">
          <Input
            type="url"
            placeholder="https://example.com"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          <Button onClick={handleUpload} disabled={loading}>
            {loading ? "Processing..." : "Upload"}
          </Button>
        </div>
      </Card>
    </div>
  )
}
```

---

## Phase 7: Testing & Refinement (Week 5)

### 7.1 Testing Checklist

- [ ] **OAuth Flow Testing**
  - Test Instagram connection
  - Test Messenger connection
  - Test multi-page selection
  - Test token refresh

- [ ] **Webhook Testing**
  - Use ngrok for local testing
  - Test Instagram message reception
  - Test Messenger message reception
  - Test webhook error handling

- [ ] **Inbox Testing**
  - Test conversation loading
  - Test message display
  - Test channel filtering
  - Test real-time updates

- [ ] **RAG Testing**
  - Test website scraping
  - Test embedding generation
  - Test retrieval accuracy
  - Test response quality

- [ ] **AI Response Testing**
  - Test response generation
  - Test RAG context usage
  - Test intent detection
  - Test latency

### 7.2 Ngrok Setup for Webhooks
```bash
# Install ngrok
brew install ngrok  # macOS
# or download from ngrok.com

# Start ngrok
ngrok http 8000

# Update .env with ngrok URL
NGROK_URL=https://your-subdomain.ngrok-free.app
```

---

## Phase 8: Deployment (Week 6)

### 8.1 Production Setup

**Environment Variables**:
```env
# Production .env
DEBUG=False
SECRET_KEY=your-secret-key
DB_NAME=saigent_prod
DB_USER=saigent_prod_user
DB_PASSWORD=secure-password
DB_HOST=your-postgres-host
DB_PORT=5432

FB_APP_ID=your-app-id
FB_APP_SECRET=your-app-secret
FB_REDIRECT_URI=https://yourdomain.com/connectors/callback/

OPENAI_API_KEY=your-openai-key
ENCRYPTION_KEY=your-fernet-key

CELERY_BROKER_URL=redis://redis:6379/0
```

**Docker Compose** (optional):
```yaml
version: '3.8'

services:
  postgres:
    image: pgvector/pgvector:pg15
    environment:
      POSTGRES_DB: saigent_db
      POSTGRES_USER: saigent_user
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:7-alpine

  backend:
    build: ./saigent-backend
    command: gunicorn saigent_core.wsgi:application --bind 0.0.0.0:8000
    volumes:
      - ./saigent-backend:/app
    ports:
      - "8000:8000"
    depends_on:
      - postgres
      - redis

  celery:
    build: ./saigent-backend
    command: celery -A saigent_core worker -l info
    depends_on:
      - redis
      - postgres

  frontend:
    build: ./saigent-frontend
    ports:
      - "3000:3000"
    depends_on:
      - backend

volumes:
  postgres_data:
```

---

## API Endpoints Summary

### Connectors
- `GET /connectors/instagram/login/` - Initiate Instagram OAuth
- `GET /connectors/instagram/callback/` - Instagram OAuth callback
- `GET /connectors/messenger/login/` - Initiate Messenger OAuth
- `GET /connectors/messenger/callback/` - Messenger OAuth callback
- `GET /connectors/accounts/` - Get connected accounts
- `POST /connectors/accounts/{id}/disconnect/` - Disconnect account

### Messaging
- `GET /messaging/conversations/` - Get conversations
- `GET /messaging/conversations/{id}/messages/` - Get messages
- `POST /messaging/send/` - Send message manually
- `POST /webhooks/instagram/` - Instagram webhook
- `POST /webhooks/messenger/` - Messenger webhook

### Knowledge
- `POST /knowledge/upload/website/` - Upload website URL
- `POST /knowledge/upload/document/` - Upload document
- `GET /knowledge/bases/` - Get knowledge bases
- `DELETE /knowledge/bases/{id}/` - Delete knowledge base

---

## Key Success Metrics

### Performance
- **Message Response Time**: < 3 seconds
- **RAG Retrieval**: < 500ms
- **Webhook Processing**: < 1 second
- **Website Scraping**: < 2 minutes for 50 pages

### Quality
- **Response Accuracy**: > 85% (manual evaluation)
- **RAG Relevance**: > 90% (context relevance)
- **Intent Detection**: > 80% accuracy

### Reliability
- **Webhook Delivery**: 99%+ success rate
- **System Uptime**: 99.5%+
- **Error Rate**: < 1%

---

## Timeline Summary

| Phase | Duration | Key Deliverables |
|-------|----------|-----------------|
| Phase 1 | Week 1 | Django setup, database, models |
| Phase 2 | Week 1-2 | OAuth flow, channel connection |
| Phase 3 | Week 2 | Webhooks, Celery tasks |
| Phase 4 | Week 3 | RAG implementation, scraping |
| Phase 5 | Week 3-4 | LangGraph AI engine |
| Phase 6 | Week 4 | Frontend integration |
| Phase 7 | Week 5 | Testing & refinement |
| Phase 8 | Week 6 | Deployment |

**Total MVP Timeline**: 6 weeks

---

## Next Steps After MVP

1. **User Authentication**: Add proper login/signup
2. **Multi-tenant Support**: Multiple businesses
3. **Analytics Dashboard**: Track AI performance
4. **Advanced RAG**: Implement HyDE, CoVe, MMR
5. **More Channels**: WhatsApp, Telegram, etc.
6. **AI Training**: Fine-tune on conversation data
7. **A/B Testing**: Test different prompts/models
8. **Mobile App**: React Native app

---

## Conclusion

This plan provides a complete roadmap for building your SAIgent MVP. The architecture leverages the existing Flask code logic (from test_insta.py and testing_login.py), migrates it to a scalable Django backend, implements advanced RAG with PostgreSQL + pgvector, and integrates LangGraph for AI orchestration.

The phased approach ensures you can iterate quickly while maintaining code quality and system reliability. Each phase builds on the previous one, with clear deliverables and testable outcomes.

**Remember**: Start simple, test thoroughly, and iterate based on user feedback. The MVP focuses on core functionality - you can always add more features later!

Good luck with your implementation! 🚀

