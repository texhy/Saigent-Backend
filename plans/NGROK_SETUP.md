# 🌐 Ngrok Setup for Meta OAuth & Webhooks

## Overview

You only need **ONE ngrok tunnel** for the backend:
- **Backend** (port 8000) - For Django API, OAuth callbacks, and webhooks

**Why only backend?**
- Meta needs to call your backend for OAuth callbacks and webhooks (requires public URL)
- Frontend (localhost:3000) can directly call backend API at localhost:8000 (no ngrok needed)

---

## 🚀 Quick Setup

### Single Ngrok Tunnel (Backend Only)
```bash
ngrok http 8000
```

**URL:** `https://xxxxx.ngrok-free.app` → `http://localhost:8000`

**That's it!** No need for frontend ngrok tunnel.

---

## 📋 Meta Developer Portal Configuration

### 1. OAuth Redirect URIs

**Instagram:**
```
https://your-backend-ngrok-url.ngrok-free.app/connectors/instagram/callback/
```

**Messenger:**
```
https://your-backend-ngrok-url.ngrok-free.app/connectors/messenger/callback/
```

### 2. Webhook URLs

**Instagram Webhook:**
```
https://your-backend-ngrok-url.ngrok-free.app/messaging/webhook/instagram/
```

**Messenger Webhook:**
```
https://your-backend-ngrok-url.ngrok-free.app/messaging/webhook/messenger/
```

### 3. Webhook Verify Token

Use the same token from your `.env` file:
```
WEBHOOK_VERIFY_TOKEN=my_secret_verify_token_12345
```

---

## 🔧 Update Your .env File

```bash
# Backend .env
FB_REDIRECT_URI=https://your-backend-ngrok-url.ngrok-free.app/connectors/instagram/callback/
FRONTEND_URL=https://your-frontend-ngrok-url.ngrok-free.app
```

---

## 📝 Step-by-Step Setup

### Step 1: Start Backend Services

**Terminal 1: Redis**
```bash
redis-server
```

**Terminal 2: Celery**
```bash
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
celery -A saigent_core worker --loglevel=info
```

**Terminal 3: Django**
```bash
cd /home/hassan/Desktop/Semester\ 7/FYP/saigent-backend
source sai_venv/bin/activate
python manage.py runserver
# OR
gunicorn saigent_core.wsgi:application --bind 0.0.0.0:8000
```

### Step 2: Start Ngrok Tunnel (Backend Only)

**Terminal 4: Backend Ngrok**
```bash
ngrok http 8000
```

**Copy the HTTPS URL** (e.g., `https://517f468b0a83.ngrok-free.app`)

**No frontend ngrok needed!** Frontend runs on localhost:3000 and calls backend at localhost:8000 directly.

### Step 3: Update Meta App Settings

1. Go to [Meta for Developers](https://developers.facebook.com/)
2. Select your app
3. Go to **Settings** → **Basic**

**App Domains:**
```
your-backend-ngrok-url.ngrok-free.app
```

4. Go to **Products** → **Instagram** → **Basic Display** (or **Instagram Graph API**)

**Valid OAuth Redirect URIs:**
```
https://your-backend-ngrok-url.ngrok-free.app/connectors/instagram/callback/
```

5. Go to **Products** → **Messenger** → **Settings**

**Webhook URL:**
```
https://your-backend-ngrok-url.ngrok-free.app/messaging/webhook/messenger/
```

**Verify Token:**
```
my_secret_verify_token_12345
```

**Subscription Fields:**
- `messages`
- `messaging_postbacks`
- `messaging_optins`

6. Go to **Products** → **Instagram** → **Webhooks**

**Webhook URL:**
```
https://your-backend-ngrok-url.ngrok-free.app/messaging/webhook/instagram/
```

**Verify Token:**
```
my_secret_verify_token_12345
```

**Subscription Fields:**
- `messages`
- `messaging_seen`

### Step 4: Update .env File

```bash
# Update these in your .env file:
FB_REDIRECT_URI=https://your-backend-ngrok-url.ngrok-free.app/connectors/instagram/callback/
FRONTEND_URL=http://localhost:3000  # Frontend is local, no ngrok needed
```

### Step 5: Test Webhook

**Test Instagram Webhook:**
```bash
curl -X GET "https://your-backend-ngrok-url.ngrok-free.app/messaging/webhook/instagram/?hub.mode=subscribe&hub.verify_token=my_secret_verify_token_12345&hub.challenge=test123"
```

**Expected response:** `test123`

**Test Messenger Webhook:**
```bash
curl -X GET "https://your-backend-ngrok-url.ngrok-free.app/messaging/webhook/messenger/?hub.mode=subscribe&hub.verify_token=my_secret_verify_token_12345&hub.challenge=test123"
```

**Expected response:** `test123`

---

## 🎯 Current Setup

You're currently forwarding to port 3000 (frontend). **You need to change it to port 8000 (backend)!**

### Correct Setup: Single Tunnel to Backend

**Stop current ngrok and restart:**
```bash
# Stop current ngrok (Ctrl+C)

# Start ngrok forwarding to BACKEND
ngrok http 8000
# URL: https://517f468b0a83.ngrok-free.app (or new URL)
```

**Update Meta settings:**
- OAuth callback: `https://your-ngrok-url.ngrok-free.app/connectors/instagram/callback/`
- Webhook: `https://your-ngrok-url.ngrok-free.app/messaging/webhook/instagram/`

**Frontend configuration:**
```typescript
// In your frontend .env.local
NEXT_PUBLIC_API_URL=http://localhost:8000  // Direct local connection, no ngrok!
```

**Why this works:**
- Frontend (localhost:3000) → Backend (localhost:8000) = **Direct local connection** ✅
- Meta → Backend = **Needs ngrok URL** (public access) ✅

---

## 📊 Ngrok Dashboard

Access ngrok web interface:
```
http://127.0.0.1:4041
```

This shows:
- All HTTP requests
- Request/response details
- Replay requests
- Inspect webhook payloads

---

## 🐛 Troubleshooting

### "Webhook verification failed"
- Check `WEBHOOK_VERIFY_TOKEN` in `.env` matches Meta settings
- Ensure webhook URL is accessible (test with curl)
- Check ngrok is forwarding correctly

### "OAuth redirect_uri mismatch"
- Verify redirect URI in Meta app settings matches exactly
- Check `FB_REDIRECT_URI` in `.env`
- Ensure no trailing slashes mismatch

### "Connection refused"
- Ensure Django is running on port 8000
- Check ngrok is forwarding to correct port
- Verify firewall isn't blocking

### "ngrok URL changes on restart"
- Use ngrok static domains (paid plan)
- OR update Meta settings each time
- OR use ngrok config file with authtoken

---

## 🔐 Security Notes

1. **Never commit ngrok URLs** to git
2. **Rotate webhook tokens** regularly
3. **Use HTTPS** (ngrok provides this automatically)
4. **Restrict IPs** in Meta app settings if possible
5. **Monitor ngrok dashboard** for suspicious requests

---

## 📝 Quick Reference

**Backend Endpoints:**
- Root: `https://your-ngrok-url.ngrok-free.app/`
- Admin: `https://your-ngrok-url.ngrok-free.app/admin/`
- Instagram OAuth: `https://your-ngrok-url.ngrok-free.app/connectors/instagram/login/`
- Instagram Callback: `https://your-ngrok-url.ngrok-free.app/connectors/instagram/callback/`
- Instagram Webhook: `https://your-ngrok-url.ngrok-free.app/messaging/webhook/instagram/`
- Messenger Webhook: `https://your-ngrok-url.ngrok-free.app/messaging/webhook/messenger/`

**Test Commands:**
```bash
# Test root endpoint
curl https://your-ngrok-url.ngrok-free.app/

# Test webhook verification
curl "https://your-ngrok-url.ngrok-free.app/messaging/webhook/instagram/?hub.mode=subscribe&hub.verify_token=YOUR_TOKEN&hub.challenge=test"
```

---

## ✅ Checklist

- [ ] Backend running on port 8000
- [ ] Frontend running on port 3000 (local, no ngrok)
- [ ] Ngrok forwarding to port 8000 (backend only)
- [ ] Meta app OAuth redirect URI updated (use ngrok URL)
- [ ] Meta app webhook URL updated (use ngrok URL)
- [ ] Webhook verify token matches
- [ ] `.env` file updated: `FB_REDIRECT_URI` = ngrok URL, `FRONTEND_URL` = localhost:3000
- [ ] Frontend `.env.local`: `NEXT_PUBLIC_API_URL` = http://localhost:8000
- [ ] Test webhook verification
- [ ] Test OAuth flow

---

**Your current ngrok URL:** `https://517f468b0a83.ngrok-free.app`

**Update it to forward to port 8000 instead of 3000!** 🚀

