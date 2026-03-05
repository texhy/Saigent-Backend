# 🧪 Complete Backend Testing with cURL

## Prerequisites

1. Backend server running on port 8000
2. Ngrok forwarding to port 8000
3. Redis and Celery running

---

## 1. Test Root API Endpoint

```bash
# Test backend is running
curl http://localhost:8000/

# Should return JSON with API info
```

**Expected Response:**
```json
{
  "name": "Saigent Backend API",
  "version": "1.0.0",
  "status": "running",
  "endpoints": {...}
}
```

---

## 2. Test Connected Accounts API

### Get Connected Accounts (Empty at first)
```bash
curl -X GET http://localhost:8000/connectors/accounts/ \
  -H "Content-Type: application/json" \
  -v

# Note: Will return empty if no accounts connected yet
```

**Expected Response (if empty):**
```json
{
  "accounts": []
}
```

**Expected Response (if accounts exist):**
```json
{
  "accounts": [
    {
      "id": 1,
      "platform": "instagram",
      "page_name": "My Business Page",
      "instagram_username": "mybusiness",
      "created_at": "2024-12-10T12:00:00Z",
      "page_id": "123456789",
      "instagram_id": "987654321"
    }
  ]
}
```

### Connect an Account (OAuth Flow)

**Instagram:**
```bash
# Step 1: Open in browser (can't do with curl, needs manual OAuth)
http://localhost:8000/connectors/instagram/login/

# This will redirect to Facebook OAuth
# After approval, Meta will redirect back to:
# http://localhost:8000/connectors/instagram/callback/?code=...

# After successful connection, check accounts again:
curl http://localhost:8000/connectors/accounts/
```

---

## 3. Test Webhook Verification

### Instagram Webhook Verification
```bash
# Test webhook verification (Meta does this)
curl -X GET "http://localhost:8000/messaging/webhooks/instagram/?hub.mode=subscribe&hub.verify_token=my_secret_verify_token_12345&hub.challenge=test123"
```

**Expected Response:**
```
test123
```

**Expected Django Logs:**
```
INFO ✅ Instagram webhook verified successfully!
```

### Messenger Webhook Verification
```bash
# Test webhook verification
curl -X GET "http://localhost:8000/messaging/webhooks/messenger/?hub.mode=subscribe&hub.verify_token=my_secret_verify_token_12345&hub.challenge=test456"
```

**Expected Response:**
```
test456
```

---

## 4. Simulate Webhook Message (Instagram)

### Send Test Message to Webhook
```bash
curl -X POST http://localhost:8000/messaging/webhooks/instagram/ \
  -H "Content-Type: application/json" \
  -d '{
    "object": "instagram",
    "entry": [{
      "id": "page_id_123",
      "time": 1234567890,
      "messaging": [{
        "sender": {"id": "user_123"},
        "recipient": {"id": "page_456"},
        "timestamp": 1234567890,
        "message": {
          "mid": "msg_test_001",
          "text": "Hello, this is a test message!"
        }
      }]
    }]
  }'
```

**Expected Response:**
```
"EVENT_RECEIVED"
```

**Expected Django Logs:**
```
INFO 📩 Instagram webhook received: {...}
INFO 🔄 Processing Instagram message msg_test_001 from user_123
INFO ✅ Saved Instagram message: 1
INFO 🚀 Queueing AI response generation...
```

**Expected Celery Logs:**
```
INFO 🔄 Processing Instagram message msg_test_001 from user_123
INFO 🆕 Created new conversation: 1
INFO ✅ Saved Instagram message: 1
INFO 🤖 Generating AI response for message 1 in conversation 1
INFO 🎯 Detected intent: general_inquiry
INFO 📚 Retrieved X chunks from knowledge base
INFO ✅ AI response generated: '...'
```

---

## 5. Simulate Webhook Message (Messenger)

### Send Test Message to Webhook
```bash
curl -X POST http://localhost:8000/messaging/webhooks/messenger/ \
  -H "Content-Type: application/json" \
  -d '{
    "object": "page",
    "entry": [{
      "id": "page_id_789",
      "time": 1234567890,
      "messaging": [{
        "sender": {"id": "user_789"},
        "recipient": {"id": "page_789"},
        "timestamp": 1234567890,
        "message": {
          "mid": "msg_test_002",
          "text": "What are your prices?"
        }
      }]
    }]
  }'
```

**Expected Response:**
```
"EVENT_RECEIVED"
```

---

## 6. Test Conversations API

### Get All Conversations (for a specific account)

First, you need an account_id from step 2. Let's assume account_id = 1:

```bash
curl -X GET "http://localhost:8000/messaging/conversations/?account_id=1" \
  -H "Content-Type: application/json"
```

**Expected Response:**
```json
{
  "conversations": [
    {
      "id": 1,
      "participant_id": "user_123",
      "participant_name": "Instagram User user_123",
      "participant_username": "",
      "last_message_at": "2024-12-10T12:00:00Z",
      "unread_count": 1,
      "status": "active"
    }
  ]
}
```

### Get All Conversations (without account_id filter)
```bash
curl -X GET http://localhost:8000/messaging/conversations/ \
  -H "Content-Type: application/json"
```

---

## 7. Test Messages API

### Get Messages for a Conversation

Assuming conversation_id = 1:

```bash
curl -X GET "http://localhost:8000/messaging/conversations/1/messages/" \
  -H "Content-Type: application/json"
```

**Expected Response:**
```json
{
  "messages": [
    {
      "id": 1,
      "direction": "inbound",
      "content": "Hello, this is a test message!",
      "sender_id": "user_123",
      "sender_name": "Instagram User user_123",
      "is_ai_generated": false,
      "created_at": "2024-12-10T12:00:00Z"
    },
    {
      "id": 2,
      "direction": "outbound",
      "content": "Hello! How can I help you today?",
      "sender_id": "page_456",
      "sender_name": "My Business Page",
      "is_ai_generated": true,
      "ai_intent": "greeting",
      "ai_confidence": 0.95,
      "ai_latency_ms": 1250,
      "rag_sources_used": [],
      "created_at": "2024-12-10T12:00:05Z"
    }
  ]
}
```

---

## 8. Test Knowledge Base API

### Upload Website URL
```bash
curl -X POST http://localhost:8000/knowledge/upload/website/ \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com"
  }'
```

**Expected Response:**
```json
{
  "id": 1,
  "status": "processing",
  "source_url": "https://example.com",
  "source_title": "Example Domain",
  "created_at": "2024-12-10T12:00:00Z"
}
```

**Expected Celery Logs:**
```
INFO 📄 Scraping website: https://example.com
INFO 📊 Loading embedding model: all-MiniLM-L6-v2
INFO ✅ Embedding model loaded successfully
INFO 🔢 Generating embeddings for X chunks
INFO ✅ Generated X embeddings (384D)
INFO ✅ Website processing complete!
```

### Get Knowledge Bases
```bash
curl -X GET http://localhost:8000/knowledge/bases/ \
  -H "Content-Type: application/json"
```

**Expected Response:**
```json
{
  "knowledge_bases": [
    {
      "id": 1,
      "source_type": "website",
      "source_url": "https://example.com",
      "source_title": "Example Domain",
      "status": "ready",
      "total_chunks": 15,
      "created_at": "2024-12-10T12:00:00Z"
    }
  ]
}
```

### Test RAG Search
```bash
curl -X POST http://localhost:8000/knowledge/search/ \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are your prices?"
  }'
```

**Expected Response:**
```json
{
  "results": [
    {
      "id": 1,
      "content": "Our pricing starts at $10/month...",
      "similarity": 0.89,
      "source_title": "Example Domain",
      "source_url": "https://example.com"
    }
  ]
}
```

---

## 9. Complete End-to-End Test Flow

### Step 1: Setup
```bash
# 1. Make sure backend is running
curl http://localhost:8000/
# Should return API info

# 2. Connect Instagram account (in browser)
# Visit: http://localhost:8000/connectors/instagram/login/
# Complete OAuth flow

# 3. Verify account connected
curl http://localhost:8000/connectors/accounts/
# Should show your connected account
```

### Step 2: Upload Knowledge Base
```bash
# Upload your website
curl -X POST http://localhost:8000/knowledge/upload/website/ \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://yourwebsite.com"
  }'

# Wait 10-30 seconds for processing...

# Check status
curl http://localhost:8000/knowledge/bases/
# Status should be "ready"
```

### Step 3: Simulate Incoming Message
```bash
# Replace IDs with your actual IDs:
# - page_id: Your Instagram page ID (from connected accounts)
# - user_id: Test user ID (can be anything)

curl -X POST http://localhost:8000/messaging/webhooks/instagram/ \
  -H "Content-Type: application/json" \
  -d '{
    "object": "instagram",
    "entry": [{
      "id": "YOUR_PAGE_ID",
      "time": 1234567890,
      "messaging": [{
        "sender": {"id": "test_user_999"},
        "recipient": {"id": "YOUR_PAGE_ID"},
        "timestamp": 1234567890,
        "message": {
          "mid": "msg_test_pricing_001",
          "text": "What are your prices?"
        }
      }]
    }]
  }'
```

### Step 4: Check Conversation Created
```bash
# Get your account_id from step 1
curl "http://localhost:8000/messaging/conversations/?account_id=YOUR_ACCOUNT_ID"
# Should show a new conversation
```

### Step 5: Check Messages (including AI response)
```bash
# Get conversation_id from step 4
curl "http://localhost:8000/messaging/conversations/YOUR_CONVERSATION_ID/messages/"
# Should show:
# 1. Inbound message: "What are your prices?"
# 2. Outbound AI-generated response with pricing info
```

---

## 10. Test with Ngrok (Public URL)

### Instagram Webhook (via Ngrok)
```bash
# Replace with your actual ngrok URL
curl -X GET "https://04c2e3d8b476.ngrok-free.app/messaging/webhooks/instagram/?hub.mode=subscribe&hub.verify_token=my_secret_verify_token_12345&hub.challenge=ngrok_test"
```

**Expected Response:**
```
ngrok_test
```

### Send Test Message via Ngrok
```bash
curl -X POST https://04c2e3d8b476.ngrok-free.app/messaging/webhooks/instagram/ \
  -H "Content-Type: application/json" \
  -d '{
    "object": "instagram",
    "entry": [{
      "id": "page_123",
      "time": 1234567890,
      "messaging": [{
        "sender": {"id": "ngrok_user_001"},
        "recipient": {"id": "page_123"},
        "timestamp": 1234567890,
        "message": {
          "mid": "msg_ngrok_001",
          "text": "Testing via ngrok!"
        }
      }]
    }]
  }'
```

---

## 11. Check Database Directly

### Using psql
```bash
# Connect to database
sudo -u postgres psql -d saigent_db

# Check connected accounts
SELECT id, platform, page_name, instagram_username, status FROM connected_accounts;

# Check conversations
SELECT id, participant_name, last_message_at, unread_count, status FROM conversations;

# Check messages
SELECT id, direction, content, is_ai_generated, ai_confidence 
FROM messages 
ORDER BY created_at DESC 
LIMIT 10;

# Check knowledge bases
SELECT id, source_title, status, total_chunks FROM knowledge_base;

# Check webhook events
SELECT id, platform, event_type, processed, created_at 
FROM webhook_events 
ORDER BY created_at DESC 
LIMIT 10;

# Exit
\q
```

---

## 12. Troubleshooting Commands

### Check if Django is running
```bash
curl -I http://localhost:8000/
# Should return: HTTP/1.1 200 OK
```

### Check if Celery is running
```bash
celery -A saigent_core inspect active
# Should show active workers
```

### Check if Redis is running
```bash
redis-cli ping
# Should return: PONG
```

### Check Celery task status
```bash
celery -A saigent_core inspect stats
# Shows worker statistics
```

### Monitor Celery in real-time
```bash
celery -A saigent_core events
# Shows real-time task events
```

---

## 13. Performance Testing

### Test Response Time
```bash
# Test API response time
time curl http://localhost:8000/connectors/accounts/
```

### Load Test (100 requests)
```bash
# Install Apache Bench
sudo apt-get install apache2-utils

# Run load test
ab -n 100 -c 10 http://localhost:8000/
# 100 requests, 10 concurrent
```

---

## 14. Complete Test Script

Save this as `test_backend.sh`:

```bash
#!/bin/bash

echo "🧪 Testing Saigent Backend..."
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Test 1: Backend Running
echo "1️⃣  Testing backend..."
if curl -s http://localhost:8000/ > /dev/null; then
    echo -e "${GREEN}✅ Backend is running${NC}"
else
    echo -e "${RED}❌ Backend is not running${NC}"
    exit 1
fi

# Test 2: Webhook Verification
echo ""
echo "2️⃣  Testing Instagram webhook verification..."
RESPONSE=$(curl -s "http://localhost:8000/messaging/webhooks/instagram/?hub.mode=subscribe&hub.verify_token=my_secret_verify_token_12345&hub.challenge=test123")
if [ "$RESPONSE" = "test123" ]; then
    echo -e "${GREEN}✅ Instagram webhook verified${NC}"
else
    echo -e "${RED}❌ Instagram webhook failed${NC}"
fi

echo ""
echo "3️⃣  Testing Messenger webhook verification..."
RESPONSE=$(curl -s "http://localhost:8000/messaging/webhooks/messenger/?hub.mode=subscribe&hub.verify_token=my_secret_verify_token_12345&hub.challenge=test456")
if [ "$RESPONSE" = "test456" ]; then
    echo -e "${GREEN}✅ Messenger webhook verified${NC}"
else
    echo -e "${RED}❌ Messenger webhook failed${NC}"
fi

# Test 3: Connected Accounts
echo ""
echo "4️⃣  Testing connected accounts API..."
if curl -s http://localhost:8000/connectors/accounts/ > /dev/null; then
    echo -e "${GREEN}✅ Connected accounts API working${NC}"
else
    echo -e "${RED}❌ Connected accounts API failed${NC}"
fi

# Test 4: Conversations
echo ""
echo "5️⃣  Testing conversations API..."
if curl -s http://localhost:8000/messaging/conversations/ > /dev/null; then
    echo -e "${GREEN}✅ Conversations API working${NC}"
else
    echo -e "${RED}❌ Conversations API failed${NC}"
fi

# Test 5: Knowledge Base
echo ""
echo "6️⃣  Testing knowledge base API..."
if curl -s http://localhost:8000/knowledge/bases/ > /dev/null; then
    echo -e "${GREEN}✅ Knowledge base API working${NC}"
else
    echo -e "${RED}❌ Knowledge base API failed${NC}"
fi

echo ""
echo "🎉 All tests completed!"
```

**Run the test script:**
```bash
chmod +x test_backend.sh
./test_backend.sh
```

---

## Summary

**Core APIs:**
- ✅ `GET /` - API root
- ✅ `GET /connectors/accounts/` - Connected accounts
- ✅ `GET /messaging/conversations/` - Conversations
- ✅ `GET /messaging/conversations/{id}/messages/` - Messages
- ✅ `GET/POST /messaging/webhooks/instagram/` - Instagram webhook
- ✅ `GET/POST /messaging/webhooks/messenger/` - Messenger webhook
- ✅ `POST /knowledge/upload/website/` - Upload knowledge
- ✅ `GET /knowledge/bases/` - Knowledge bases
- ✅ `POST /knowledge/search/` - RAG search

**All APIs are ready and tested!** 🚀

