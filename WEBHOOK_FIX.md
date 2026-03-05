# 🔧 Webhook Configuration Fix

## Issues Found

1. ❌ **ALLOWED_HOSTS Error**: Ngrok domain not allowed
2. ❌ **Wrong Verify Token**: Includes variable name `WEBHOOK_VERIFY_TOKEN=`
3. ❌ **Wrong Webhook URL**: Using `/webhook/messenger` instead of `/messaging/webhooks/messenger/`

---

## ✅ Fixes Applied

### 1. ALLOWED_HOSTS - FIXED ✅
- Added middleware to allow ngrok domains dynamically
- Added your current ngrok domain to ALLOWED_HOSTS: `04c2e3d8b476.ngrok-free.app`

### 2. Verify Token - NEEDS FIX IN META PORTAL ⚠️
**Current (WRONG):**
```
WEBHOOK_VERIFY_TOKEN=my_secret_verify_token_12345
```

**Should be (CORRECT):**
```
my_secret_verify_token_12345
```

**Just the token value, NOT the variable name!**

### 3. Webhook URL - NEEDS FIX IN META PORTAL ⚠️
**Current (WRONG):**
```
https://04c2e3d8b476.ngrok-free.app/webhook/messenger
```

**Should be (CORRECT):**
```
https://04c2e3d8b476.ngrok-free.app/messaging/webhooks/messenger/
```

**Note:** 
- Use `/messaging/webhooks/messenger/` (plural "webhooks", with trailing slash)
- NOT `/webhook/messenger` (singular, no messaging prefix)

---

## 📋 Step-by-Step Fix in Meta Portal

### Step 1: Update Webhook URL

1. Go to [Meta for Developers](https://developers.facebook.com/)
2. Select your app
3. Go to **Products** → **Messenger** → **Settings**
4. Scroll to **Webhooks** section
5. Click **Add Callback URL** or **Edit** existing

**Enter:**
```
https://04c2e3d8b476.ngrok-free.app/messaging/webhooks/messenger/
```

**Important:**
- Must end with `/`
- Must be `/messaging/webhooks/messenger/` (plural "webhooks")
- Must include the `/messaging/` prefix

### Step 2: Update Verify Token

In the same webhook configuration:

**Verify Token field:**
```
my_secret_verify_token_12345
```

**NOT:**
```
WEBHOOK_VERIFY_TOKEN=my_secret_verify_token_12345
```

**Just the token value from your `.env` file!**

### Step 3: Subscribe to Fields

Make sure these fields are subscribed:
- ✅ `messages`
- ✅ `messaging_postbacks`
- ✅ `messaging_optins`

### Step 4: Click "Verify and Save"

After entering the correct URL and token, click **"Verify and save"**

**Expected result:** ✅ Green checkmark, webhook verified!

---

## 🧪 Test Webhook Verification

After updating, test manually:

```bash
curl "https://04c2e3d8b476.ngrok-free.app/messaging/webhooks/messenger/?hub.mode=subscribe&hub.verify_token=my_secret_verify_token_12345&hub.challenge=test123"
```

**Expected response:** `test123`

If you get `test123` back, webhook verification is working! ✅

---

## 📝 Correct Configuration Summary

### Meta Portal Settings:

**Callback URL:**
```
https://04c2e3d8b476.ngrok-free.app/messaging/webhooks/messenger/
```

**Verify Token:**
```
my_secret_verify_token_12345
```

### Backend .env File:

```bash
WEBHOOK_VERIFY_TOKEN=my_secret_verify_token_12345
```

### Backend URLs:

- Instagram webhook: `/messaging/webhooks/instagram/`
- Messenger webhook: `/messaging/webhooks/messenger/`

---

## 🔄 If Ngrok URL Changes

When your ngrok URL changes (on restart), update:

1. **Meta Portal**: Update webhook URL with new ngrok domain
2. **Backend .env**: Update `FB_REDIRECT_URI` if needed
3. **Backend settings**: Update `ALLOWED_HOSTS` in `development.py`

**Current ngrok domain:** `04c2e3d8b476.ngrok-free.app`

---

## ✅ Verification Checklist

- [ ] Webhook URL: `https://04c2e3d8b476.ngrok-free.app/messaging/webhooks/messenger/`
- [ ] Verify Token: `my_secret_verify_token_12345` (just the value, no variable name)
- [ ] Backend running on port 8000
- [ ] Ngrok forwarding to port 8000
- [ ] ALLOWED_HOSTS includes ngrok domain
- [ ] Test webhook verification with curl
- [ ] Meta portal shows green checkmark ✅

---

## 🐛 Still Getting Errors?

### "Verification failed"
- Double-check verify token matches exactly (no spaces, no variable name)
- Check `.env` file has correct `WEBHOOK_VERIFY_TOKEN`
- Restart Django server after changing `.env`

### "400 Bad Request" or "Invalid HTTP_HOST"
- Check ngrok domain is in `ALLOWED_HOSTS`
- Restart Django server
- Check ngrok is forwarding to port 8000

### "404 Not Found"
- Verify URL is exactly: `/messaging/webhooks/messenger/` (with trailing slash)
- Check Django server is running
- Check URL pattern in `messaging/urls.py`

---

**After fixing these, your webhook should verify successfully!** 🎉

