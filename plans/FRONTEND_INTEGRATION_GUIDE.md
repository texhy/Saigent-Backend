# 🔗 Frontend Integration Guide

## Issue Identified

**Backend is working perfectly:**
- ✅ Webhooks receiving messages (200 OK)
- ✅ Conversations saved to database
- ✅ Connected accounts working
- ✅ All APIs functional

**Frontend is NOT connected:**
- ❌ Using MOCK_DATA instead of real API calls
- ❌ Not fetching connected accounts
- ❌ Not fetching conversations
- ❌ Not showing real messages

---

## Backend APIs (Ready to Use)

### 1. Get Connected Accounts
```
GET http://localhost:8000/connectors/accounts/
```
**Response:**
```json
{
  "accounts": [
    {
      "id": 1,
      "platform": "instagram",
      "page_name": "My Business Page",
      "instagram_username": "mybusiness",
      "created_at": "2024-12-10T12:00:00Z"
    }
  ]
}
```

### 2. Get Conversations
```
GET http://localhost:8000/messaging/conversations/?account_id=1
```
**Response:**
```json
{
  "conversations": [
    {
      "id": 1,
      "participant_name": "John Doe",
      "participant_username": "johndoe",
      "last_message_at": "2024-12-10T12:00:00Z",
      "unread_count": 2,
      "status": "active"
    }
  ]
}
```

### 3. Get Messages
```
GET http://localhost:8000/messaging/conversations/1/messages/
```
**Response:**
```json
{
  "messages": [
    {
      "id": 1,
      "direction": "inbound",
      "content": "Hello!",
      "sender_name": "John Doe",
      "is_ai_generated": false,
      "created_at": "2024-12-10T12:00:00Z"
    },
    {
      "id": 2,
      "direction": "outbound",
      "content": "Hi John! How can I help?",
      "sender_name": "My Business",
      "is_ai_generated": true,
      "ai_confidence": 0.95,
      "created_at": "2024-12-10T12:00:05Z"
    }
  ]
}
```

---

## Frontend Integration Steps

### Step 1: Create API Client

**File:** `saigent-frontend/lib/api.ts`

```typescript
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export async function getConnectedAccounts() {
  const response = await fetch(`${API_URL}/connectors/accounts/`, {
    credentials: 'include', // Important: Include session cookies
  })
  return response.json()
}

export async function getConversations(accountId: string) {
  const response = await fetch(
    `${API_URL}/messaging/conversations/?account_id=${accountId}`,
    { credentials: 'include' }
  )
  return response.json()
}

export async function getMessages(conversationId: string) {
  const response = await fetch(
    `${API_URL}/messaging/conversations/${conversationId}/messages/`,
    { credentials: 'include' }
  )
  return response.json()
}

export async function sendMessage(conversationId: string, text: string) {
  const response = await fetch(
    `${API_URL}/messaging/conversations/${conversationId}/send/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({ text }),
    }
  )
  return response.json()
}
```

### Step 2: Update Inbox Page

**File:** `saigent-frontend/app/dashboard/inbox/page.tsx`

Replace mock data with real API calls:

```typescript
"use client"

import { useState, useEffect } from "react"
import { getConnectedAccounts, getConversations, getMessages, sendMessage } from "@/lib/api"

export default function InboxPage() {
  const [accounts, setAccounts] = useState([])
  const [conversations, setConversations] = useState([])
  const [messages, setMessages] = useState([])
  const [selectedConv, setSelectedConv] = useState(null)
  const [selectedAccount, setSelectedAccount] = useState(null)
  const [loading, setLoading] = useState(true)

  // Load connected accounts on mount
  useEffect(() => {
    loadAccounts()
  }, [])

  // Load conversations when account selected
  useEffect(() => {
    if (selectedAccount) {
      loadConversations(selectedAccount.id)
    }
  }, [selectedAccount])

  // Load messages when conversation selected
  useEffect(() => {
    if (selectedConv) {
      loadMessages(selectedConv.id)
    }
  }, [selectedConv])

  async function loadAccounts() {
    try {
      const data = await getConnectedAccounts()
      setAccounts(data.accounts)
      if (data.accounts.length > 0) {
        setSelectedAccount(data.accounts[0])
      }
    } catch (error) {
      console.error('Error loading accounts:', error)
    }
  }

  async function loadConversations(accountId) {
    try {
      const data = await getConversations(accountId)
      setConversations(data.conversations)
      if (data.conversations.length > 0) {
        setSelectedConv(data.conversations[0])
      }
    } catch (error) {
      console.error('Error loading conversations:', error)
    } finally {
      setLoading(false)
    }
  }

  async function loadMessages(conversationId) {
    try {
      const data = await getMessages(conversationId)
      setMessages(data.messages)
    } catch (error) {
      console.error('Error loading messages:', error)
    }
  }

  async function handleSendMessage(text) {
    if (!selectedConv || !text.trim()) return
    
    try {
      await sendMessage(selectedConv.id, text)
      // Reload messages to show the sent message
      loadMessages(selectedConv.id)
    } catch (error) {
      console.error('Error sending message:', error)
    }
  }

  return (
    <div className="space-y-6">
      {/* Account selector */}
      <div className="flex gap-2">
        {accounts.map((account) => (
          <button
            key={account.id}
            onClick={() => setSelectedAccount(account)}
            className={selectedAccount?.id === account.id ? 'active' : ''}
          >
            {account.platform}: {account.page_name}
          </button>
        ))}
      </div>

      {/* Conversations list */}
      <div className="flex gap-4">
        <div className="w-1/3">
          {conversations.map((conv) => (
            <div
              key={conv.id}
              onClick={() => setSelectedConv(conv)}
              className={selectedConv?.id === conv.id ? 'active' : ''}
            >
              {conv.participant_name}
              {conv.unread_count > 0 && (
                <span className="badge">{conv.unread_count}</span>
              )}
            </div>
          ))}
        </div>

        {/* Messages */}
        <div className="w-2/3">
          {messages.map((msg) => (
            <div key={msg.id} className={msg.direction}>
              <p>{msg.content}</p>
              {msg.is_ai_generated && (
                <span className="ai-badge">AI • {msg.ai_confidence}%</span>
              )}
            </div>
          ))}

          {/* Send message form */}
          <form onSubmit={(e) => {
            e.preventDefault()
            const text = e.target.message.value
            handleSendMessage(text)
            e.target.reset()
          }}>
            <input name="message" placeholder="Type a message..." />
            <button type="submit">Send</button>
          </form>
        </div>
      </div>
    </div>
  )
}
```

### Step 3: Environment Variables

**File:** `saigent-frontend/.env.local`

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Step 4: CORS Configuration (Already Done)

The backend already allows localhost:3000:
```python
# saigent-backend/saigent_core/settings/development.py
CORS_ALLOWED_ORIGINS = [
    'http://localhost:3000',
    'http://127.0.0.1:3000',
]
```

---

## Testing the Integration

### 1. Backend Running
```bash
cd saigent-backend
source sai_venv/bin/activate
python manage.py runserver
# Server at http://localhost:8000
```

### 2. Frontend Running
```bash
cd saigent-frontend
npm run dev
# Server at http://localhost:3000
```

### 3. Test API Endpoints

**Test 1: Get Connected Accounts**
```bash
curl http://localhost:8000/connectors/accounts/ \
  -H "Cookie: sessionid=your_session_id"
```

**Test 2: Get Conversations**
```bash
curl "http://localhost:8000/messaging/conversations/?account_id=1" \
  -H "Cookie: sessionid=your_session_id"
```

### 4. Check Browser Console

Open http://localhost:3000/dashboard/inbox and check:
1. Network tab - should see API calls to localhost:8000
2. Console - should see data logs, not mock data
3. UI - should show real conversations from database

---

## Real-time Updates (Optional)

For real-time message updates, you can:

### Option 1: Polling (Simple)
```typescript
useEffect(() => {
  const interval = setInterval(() => {
    if (selectedConv) {
      loadMessages(selectedConv.id)
    }
  }, 5000) // Poll every 5 seconds

  return () => clearInterval(interval)
}, [selectedConv])
```

### Option 2: WebSockets (Advanced)
- Use Django Channels
- Real-time message delivery
- Better user experience

---

## Debugging

### Frontend not getting data?

**Check session cookies:**
```typescript
// In browser console:
document.cookie
// Should show sessionid
```

**Check fetch credentials:**
```typescript
// Must include credentials
fetch(url, { credentials: 'include' })
```

### CORS errors?

**Check backend logs:**
```
CORS_ALLOWED_ORIGINS = ['http://localhost:3000']
```

**Check request origin:**
```typescript
// Frontend must run on localhost:3000
```

### Empty response?

**Check session_id:**
- Backend uses session_id to filter accounts
- Make sure OAuth flow completed and created session
- Check: `request.session.get('session_id')`

---

## Summary

**What's working:**
- ✅ Backend APIs
- ✅ Database storage
- ✅ Webhooks
- ✅ AI responses

**What needs to be done:**
- ⏳ Create API client in frontend
- ⏳ Replace mock data with API calls
- ⏳ Add loading states
- ⏳ Add error handling
- ⏳ Test end-to-end flow

**The backend is 100% ready. You just need to connect the frontend!**

---

## Quick Start

1. Add `.env.local` to frontend:
   ```bash
   NEXT_PUBLIC_API_URL=http://localhost:8000
   ```

2. Create `lib/api.ts` with API functions

3. Update `app/dashboard/inbox/page.tsx` to use real APIs

4. Test: Send a message on Instagram/Messenger → It should appear in your frontend inbox

That's it! The backend is done, now connect the frontend.

