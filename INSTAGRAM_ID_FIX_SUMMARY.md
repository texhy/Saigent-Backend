# Instagram ID Mismatch Fix - Complete Summary

## 🔴 The Problem

**Root Cause**: Instagram webhooks send `recipient.id` as the **Instagram Professional Account ID** (`user_id`), but the code was storing and looking up using the **app-scoped ID** (`id`). These IDs don't match, causing account lookup to fail.

### The Mismatch:
- **During OAuth**: We stored `instagram_id = ig_account['id']` (app-scoped ID from `/me/accounts`)
- **In Webhooks**: Meta sends `recipient.id = user_id` (Professional Account ID)
- **Result**: `ConnectedAccount.objects.get(instagram_id=recipient_id)` fails → task returns early → no conversation/message created → UI shows nothing

---

## ✅ Fixes Applied

### 1. **Added `instagram_user_id` Field** ✅
- **File**: `connectors/models.py`
- **Change**: Added `instagram_user_id` field to store the Professional Account ID
- **Migration**: Created and applied `0002_add_instagram_user_id.py`

```python
instagram_id = models.CharField(...)  # App-scoped ID
instagram_user_id = models.CharField(..., db_index=True)  # Professional Account ID (for webhooks)
```

### 2. **Updated Instagram Service** ✅
- **File**: `connectors/services/instagram_service.py`
- **Change**: Now fetches `user_id` from Instagram Graph API during OAuth
- **API Call**: `GET https://graph.instagram.com/{ig_id}?fields=id,username,account_type,user_id`

```python
# Fetches both IDs:
ig_account['id'] = ig_data.get('id')  # App-scoped ID
ig_account['user_id'] = ig_data.get('user_id')  # Professional Account ID (for webhooks)
```

### 3. **Updated OAuth Callback** ✅
- **File**: `connectors/views.py`
- **Change**: Stores both `instagram_id` (app-scoped) and `instagram_user_id` (professional account ID)

```python
account, created = ConnectedAccount.objects.update_or_create(
    ...
    defaults={
        'instagram_id': ig_app_scoped_id,  # App-scoped ID
        'instagram_user_id': ig_user_id,  # Professional Account ID (for webhook matching)
        ...
    }
)
```

### 4. **Robust Account Lookup in Tasks** ✅
- **File**: `messaging/tasks.py`
- **Change**: Tries multiple lookup strategies with detailed logging

**Lookup Strategy (in order)**:
1. **Primary**: `instagram_user_id = recipient_id` (what webhooks send)
2. **Fallback 1**: `instagram_id = recipient_id` (app-scoped ID)
3. **Fallback 2**: `page_id = recipient_id` (last resort)

**Benefits**:
- Works even if `user_id` wasn't stored initially
- Provides helpful error messages showing all available accounts
- Logs warnings when using fallback strategies

### 5. **Enhanced Logging** ✅
- **Files**: `messaging/webhooks.py`, `messaging/tasks.py`
- **Changes**: Added detailed logging at every step

**New Log Messages**:
- `🚀 Queueing Celery task: process_instagram_message for mid={message_id}, sender={sender_id}, recipient={recipient_id}`
- `✅ Celery task queued successfully - Task ID: {task_result.id}, mid={message_id}`
- `✅ Found connected Instagram account by user_id: {account.page_name}`
- Detailed error messages showing all available accounts when lookup fails

### 6. **Fixed Webhook Response Format** ✅
- **File**: `messaging/webhooks.py`
- **Change**: Returns plain text `"EVENT_RECEIVED"` instead of JSON (matching test files)

---

## 📋 Migration Steps

### For Existing Accounts:
If you have existing Instagram accounts connected, you need to **reconnect them** to populate the `instagram_user_id` field:

1. **Option A**: Disconnect and reconnect via the frontend
2. **Option B**: Manually update via Django shell:

```python
from connectors.models import ConnectedAccount
from connectors.services.instagram_service import InstagramService

accounts = ConnectedAccount.objects.filter(platform='instagram', instagram_user_id__isnull=True)

for account in accounts:
    try:
        page_token = account.get_access_token()
        ig_service = InstagramService()
        
        # Fetch user_id
        ig_response = requests.get(
            f"https://graph.instagram.com/{account.instagram_id}",
            params={
                "fields": "id,username,account_type,user_id",
                "access_token": page_token,
            }
        )
        if ig_response.status_code == 200:
            ig_data = ig_response.json()
            account.instagram_user_id = ig_data.get('user_id')
            account.save()
            print(f"Updated account {account.id}: user_id={account.instagram_user_id}")
    except Exception as e:
        print(f"Failed to update account {account.id}: {e}")
```

---

## 🧪 Testing Checklist

### 1. **Verify Migration Applied**
```bash
python manage.py migrate
# Should show: Applying connectors.0002_add_instagram_user_id... OK
```

### 2. **Reconnect Instagram Account**
- Go to frontend → Connect Instagram
- Check logs for: `Fetched Instagram user_id for {username}: {user_id}`
- Verify database: `instagram_user_id` should be populated

### 3. **Send Test Message**
- Send a DM to your Instagram account
- Check Django logs for:
  ```
  📩 Instagram webhook received - Object: instagram, Entries: 1
  📦 Processing 1 entry/entries
  📨 Found 1 messaging event(s) in entry
  📬 New Instagram message - From: {sender_id}, To: {recipient_id}, ID: {message_id}
  🚀 Queueing Celery task: process_instagram_message for mid={message_id}...
  ✅ Celery task queued successfully - Task ID: {task_id}
  ```

### 4. **Check Celery Logs**
- Should see:
  ```
  🔄 Processing Instagram message {message_id} from {sender_id}
  ✅ Found connected Instagram account by user_id: {page_name}
  ✅ Saved Instagram message: {message_id}
  🚀 Queueing AI draft generation...
  ```

### 5. **Verify Database**
```python
from messaging.models import Message, Conversation
from connectors.models import ConnectedAccount

# Check accounts have user_id
ConnectedAccount.objects.filter(platform='instagram').values('id', 'page_name', 'instagram_id', 'instagram_user_id')

# Check messages were created
Message.objects.filter(direction='inbound').order_by('-created_at')[:5]

# Check conversations
Conversation.objects.all().order_by('-created_at')[:5]
```

### 6. **Check Frontend**
- Messages should appear **without refresh**
- Drafts should appear in the draft queue
- No need to manually sync

---

## 🔍 Debugging Commands

### Check Webhook Events
```python
from messaging.models import WebhookEvent
WebhookEvent.objects.filter(platform='instagram').order_by('-created_at')[:5]
```

### Check Account IDs
```python
from connectors.models import ConnectedAccount
for acc in ConnectedAccount.objects.filter(platform='instagram'):
    print(f"Account {acc.id}: instagram_id={acc.instagram_id}, instagram_user_id={acc.instagram_user_id}, page_id={acc.page_id}")
```

### Test Celery Task Manually
```python
from messaging.tasks import process_instagram_message

# Simulate webhook event
test_event = {
    "sender": {"id": "123456789"},
    "recipient": {"id": "YOUR_INSTAGRAM_USER_ID"},  # Use the user_id, not app-scoped ID
    "message": {"text": "Test message", "mid": "test-mid-123"},
    "timestamp": 1234567890
}

process_instagram_message.delay(test_event)
```

---

## 📊 Expected Flow (After Fix)

```
1. Meta sends webhook → POST /messaging/webhooks/instagram/
   ├─ View logs: "📩 Instagram webhook received"
   ├─ View logs: "📬 New Instagram message - From: {sender}, To: {recipient_id}"
   └─ View logs: "🚀 Queueing Celery task... ✅ Task ID: {id}"

2. Celery task executes
   ├─ Task logs: "🔄 Processing Instagram message..."
   ├─ Task logs: "✅ Found connected Instagram account by user_id: {page_name}"
   ├─ Task creates: Conversation
   ├─ Task creates: Message (inbound)
   └─ Task queues: generate_ai_draft

3. AI Draft Generation
   ├─ Creates: AIResponseDraft (status='pending')
   └─ Logs: "✅ Created AI draft {id}"

4. Frontend (Auto-polling)
   ├─ Fetches: /messaging/conversations/
   ├─ Fetches: /messaging/drafts/
   └─ Displays: New conversation + draft in UI
```

---

## ⚠️ Important Notes

1. **Existing Accounts**: Must reconnect to populate `instagram_user_id`
2. **Webhook Recipient ID**: Always use `instagram_user_id` for matching (not `instagram_id`)
3. **Celery Worker**: Must be running for tasks to execute
4. **Redis**: Must be running for Celery message broker

---

## 🎯 Success Indicators

✅ **Webhook logs show**: Task queued successfully  
✅ **Celery logs show**: Processing message + Found account  
✅ **Database has**: New Conversation + Message records  
✅ **Frontend shows**: New conversation + draft (without refresh)  

If all ✅, the fix is working!

