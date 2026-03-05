# Instagram Webhook Account Lookup Fix

## Problem

The Instagram webhook handler was failing to find `ConnectedAccount` records because it was looking up by the wrong field.

### Root Cause

According to the Meta Graph API documentation and the working test files (`test_insta.py`, `testing_login.py`):

- **Instagram webhooks send `recipient.id` as the Facebook Page ID (`page_id`), NOT the Instagram account ID**
- Instagram messaging is accessed through the linked Facebook Page, not directly via Instagram account ID
- The webhook format: `recipient.id = page_id` (Facebook Page ID)

### Previous Implementation (Incorrect)

The code was trying to match by:
1. `instagram_user_id` (first)
2. `instagram_id` (fallback)
3. `page_id` (last resort)

This was backwards! Since webhooks send `page_id`, the lookup should prioritize `page_id` first.

### Impact

- Webhooks were received successfully ✅
- Celery tasks were queued ✅
- But `ConnectedAccount` lookup failed ❌
- No `Conversation` or `Message` records created ❌
- Frontend showed no messages ❌

## Solution

### 1. Fixed Account Lookup Order (`messaging/tasks.py`)

Changed the lookup strategy to prioritize `page_id`:

```python
# Strategy 1: Match by page_id (PRIMARY - this is what Instagram webhooks send)
account = ConnectedAccount.objects.get(
    page_id=recipient_id,
    platform='instagram',
    status='active'
)
```

Fallback strategies (in order):
- `page_id` (primary - what webhooks send)
- `instagram_user_id` (fallback)
- `instagram_id` (last resort)

### 2. Updated Webhook Handler Comments (`messaging/webhooks.py`)

Added clarifying comments that `recipient.id` is the Facebook Page ID for Instagram webhooks:

```python
# CRITICAL: For Instagram webhooks, recipient.id is the Facebook Page ID (page_id)
# NOT the Instagram account ID. This matches the API docs where Instagram messaging
# is accessed through the linked Facebook Page.
recipient_id = event.get('recipient', {}).get('id')
```

### 3. Fixed OAuth Callback Comments (`connectors/views.py`)

Corrected the comment that incorrectly stated `user_id` is what webhooks send:

```python
# NOTE: Instagram webhooks send recipient.id as the Facebook Page ID (page['id']), NOT the Instagram user_id
# So we store page_id for webhook matching, and user_id for reference/debugging
```

Also explicitly set `page_id` in the `defaults` dict for clarity.

## Verification

After this fix:

1. ✅ Webhook receives event with `recipient.id = page_id`
2. ✅ Celery task looks up `ConnectedAccount` by `page_id`
3. ✅ Account found successfully
4. ✅ `Conversation` and `Message` records created
5. ✅ Frontend displays messages

## API Documentation Reference

From `API_DOCUMENTATION.md`:

### Instagram Webhook Format
```json
{
  "object": "instagram",
  "entry": [{
    "id": "page_id",              // 👈 page id
    "messaging": [{
      "sender": {"id": "user_id"},
      "recipient": {"id": "page_id"},  // 👈 page id again
      "message": {...}
    }]
  }]
}
```

### Key Points
- Instagram messaging is accessed through the linked Facebook Page
- Webhooks send `recipient.id` as the Facebook Page ID
- All Instagram API calls use `page_id`, not `ig_id`
- Conversations: `GET /{page-id}/conversations?platform=instagram`
- Send messages: `POST /{page-id}/messages`

## Testing

To verify the fix works:

1. **Check webhook logs**: Should see `recipient_id` matching a `page_id` in your database
2. **Check Celery logs**: Should see "✅ Found connected Instagram account by page_id"
3. **Check database**: New `Conversation` and `Message` records should be created
4. **Check frontend**: Messages should appear in the UI

## Related Files

- `messaging/tasks.py` - Fixed `process_instagram_message` lookup
- `messaging/webhooks.py` - Added clarifying comments
- `connectors/views.py` - Fixed OAuth callback comments and defaults

## Notes

- Messenger webhooks were already correct (they use `page_id` lookup)
- This fix aligns Instagram webhook handling with the working test files
- The `instagram_user_id` field is still stored for reference/debugging, but not used for webhook matching

