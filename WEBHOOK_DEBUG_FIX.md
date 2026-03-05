# Webhook Debugging Fixes

## Issues Found and Fixed

### 1. **Response Format Issue** ✅ FIXED
**Problem**: Django was returning JSON response `Response("EVENT_RECEIVED")` instead of plain text.

**Test Files**: Return plain text `"EVENT_RECEIVED", 200`
**Django (Before)**: `Response("EVENT_RECEIVED", status=200)` → Returns JSON
**Django (After)**: `HttpResponse("EVENT_RECEIVED", content_type='text/plain', status=200)` → Returns plain text

**Impact**: Meta expects plain text response. JSON responses might cause Meta to retry or mark webhook as failed.

---

### 2. **Data Parsing Issue** ✅ FIXED
**Problem**: Using DRF's `request.data` which might not properly parse raw JSON body.

**Fix**: Now using `request.body.decode('utf-8')` and `json.loads()` directly, matching the test file approach.

---

### 3. **Missing Recipient ID** ✅ FIXED
**Problem**: Some webhook events might not have `recipient` at the event level (it might be at entry level).

**Fix**: Added fallback to get recipient from entry level if missing in event.

---

### 4. **Celery Task Serialization** ✅ FIXED
**Problem**: Event dict might not be properly JSON-serializable for Celery.

**Fix**: Added `json.loads(json.dumps(event))` to ensure the event is fully serializable before passing to Celery.

---

### 5. **Better Error Handling & Logging** ✅ ADDED
- Added comprehensive logging at each step
- Better error messages for debugging
- Logs task IDs when Celery tasks are queued
- Warns about missing fields instead of silently failing

---

### 6. **Removed DRF Decorator** ✅ FIXED
**Problem**: `@api_view` decorator might interfere with raw request body access.

**Fix**: Changed to `@require_http_methods(["GET", "POST"])` which is a standard Django decorator.

---

## Key Changes Summary

### Before:
```python
@api_view(['GET', 'POST'])
def instagram_webhook(request):
    data = request.data  # DRF parsed data
    process_instagram_message.delay(event)
    return Response("EVENT_RECEIVED", status=200)  # Returns JSON
```

### After:
```python
@require_http_methods(["GET", "POST"])
def instagram_webhook(request):
    data = json.loads(request.body.decode('utf-8'))  # Raw JSON parsing
    event_copy = json.loads(json.dumps(event))  # Ensure serializable
    process_instagram_message.delay(event_copy)
    return HttpResponse("EVENT_RECEIVED", content_type='text/plain', status=200)  # Plain text
```

---

## Testing Checklist

1. **Verify Celery Worker is Running**:
   ```bash
   celery -A saigent_core worker --loglevel=info
   ```

2. **Check Webhook Logs**:
   - Look for: `📩 Instagram webhook received`
   - Look for: `🚀 Queueing Celery task`
   - Look for: `✅ Celery task queued successfully`

3. **Check Celery Logs**:
   - Look for: `🔄 Processing Instagram message`
   - Look for: `✅ Saved Instagram message`

4. **Test Webhook Manually**:
   ```bash
   curl -X POST http://localhost:8000/messaging/webhooks/instagram/ \
     -H "Content-Type: application/json" \
     -d '{
       "object": "instagram",
       "entry": [{
         "messaging": [{
           "sender": {"id": "123"},
           "recipient": {"id": "456"},
           "message": {"text": "Test", "mid": "msg123"},
           "timestamp": 1234567890
         }]
       }]
     }'
   ```

5. **Check Database**:
   - `WebhookEvent` table should have new entries
   - `Message` table should have new inbound messages
   - `AIResponseDraft` table should have new drafts

---

## Common Issues & Solutions

### Issue: "Celery task not executing"
**Solution**: 
- Ensure Celery worker is running
- Check Redis is running: `redis-cli ping`
- Verify tasks are registered: Check Celery logs for task names

### Issue: "No recipient_id found"
**Solution**: 
- Check webhook payload structure
- Verify `ConnectedAccount` exists with matching `instagram_id` or `page_id`
- Check logs for recipient ID extraction

### Issue: "Webhook returns 500"
**Solution**:
- Check Django logs for exceptions
- Verify `WEBHOOK_VERIFY_TOKEN` is set correctly
- Check database connection

---

## Next Steps

1. **Restart Django server** to apply changes
2. **Restart Celery worker** to ensure tasks are registered
3. **Send a test message** from Instagram/Messenger
4. **Monitor logs** for the new detailed logging
5. **Check frontend** - drafts should appear automatically (no refresh needed)

---

## Debugging Commands

```bash
# Check Celery worker status
celery -A saigent_core inspect active

# Check registered tasks
celery -A saigent_core inspect registered

# Check Redis connection
redis-cli ping

# View recent webhook events
python manage.py shell
>>> from messaging.models import WebhookEvent
>>> WebhookEvent.objects.order_by('-created_at')[:5]
```

