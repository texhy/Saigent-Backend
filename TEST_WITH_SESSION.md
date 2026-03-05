# Testing APIs with Session

## The Problem

Some endpoints require `session_id`:
- `/messaging/conversations/` ❌ 401
- `/knowledge/bases/` ❌ 401
- `/knowledge/upload/website/` ❌ 401

## Solution 1: Use Browser OAuth Flow

### Step 1: Complete OAuth in Browser
```
http://localhost:8000/connectors/instagram/login/
```

### Step 2: Get Session Cookie

After OAuth completes:
1. Open DevTools (F12)
2. Application → Cookies → http://localhost:8000
3. Copy `sessionid` value

### Step 3: Use in cURL
```bash
curl http://localhost:8000/messaging/conversations/ \
  -H "Cookie: sessionid=YOUR_SESSION_ID_HERE"
```

---

## Solution 2: Create Test Session Endpoint

Add this temporary endpoint for testing:

**File:** `connectors/views.py`

Add at the end:
```python
@api_view(['GET'])
def create_test_session(request):
    """Create a test session for API testing (DEV ONLY)"""
    import uuid
    session_id = str(uuid.uuid4())
    request.session['session_id'] = session_id
    
    return Response({
        "session_id": session_id,
        "message": "Test session created. Use this session for testing.",
        "cookie": f"sessionid={request.session.session_key}"
    })
```

**File:** `connectors/urls.py`

Add to urlpatterns:
```python
path('test/create-session/', views.create_test_session, name='create-test-session'),
```

### Usage:

1. **Create session:**
   ```bash
   curl -c cookies.txt http://localhost:8000/connectors/test/create-session/
   ```
   This saves the session cookie to `cookies.txt`

2. **Use session in requests:**
   ```bash
   curl -b cookies.txt http://localhost:8000/messaging/conversations/
   curl -b cookies.txt http://localhost:8000/knowledge/bases/
   ```

---

## Solution 3: Test Script with Session

**File:** `test_with_session.sh`

```bash
#!/bin/bash

echo "🧪 Testing APIs with Session..."

# Step 1: Create session and save cookie
echo "1️⃣  Creating test session..."
curl -s -c cookies.txt http://localhost:8000/connectors/test/create-session/ > /dev/null
echo "✅ Session created"

# Step 2: Test connected accounts
echo ""
echo "2️⃣  Testing connected accounts..."
curl -s -b cookies.txt http://localhost:8000/connectors/accounts/ | jq

# Step 3: Test conversations
echo ""
echo "3️⃣  Testing conversations..."
curl -s -b cookies.txt http://localhost:8000/messaging/conversations/ | jq

# Step 4: Test knowledge bases
echo ""
echo "4️⃣  Testing knowledge bases..."
curl -s -b cookies.txt http://localhost:8000/knowledge/bases/ | jq

# Step 5: Upload test website
echo ""
echo "5️⃣  Uploading test website..."
curl -s -b cookies.txt -X POST http://localhost:8000/knowledge/upload/website/ \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}' | jq

# Step 6: Check knowledge bases again
echo ""
echo "6️⃣  Checking knowledge bases again..."
sleep 2
curl -s -b cookies.txt http://localhost:8000/knowledge/bases/ | jq

# Cleanup
rm cookies.txt
echo ""
echo "🎉 Testing complete!"
```

**Run:**
```bash
chmod +x test_with_session.sh
./test_with_session.sh
```

---

## OAuth Redirect Flow

### What Happens After Login:

1. **User clicks "Connect Instagram"**
   ```
   http://localhost:8000/connectors/instagram/login/
   ```

2. **Backend creates session and redirects to Facebook**
   ```
   https://www.facebook.com/v21.0/dialog/oauth?...
   ```

3. **User approves on Facebook**

4. **Facebook redirects back to callback**
   ```
   http://localhost:8000/connectors/instagram/callback/?code=...
   ```

5. **Backend exchanges code for token, saves account**

6. **Backend redirects to frontend**
   ```
   http://localhost:3000/dashboard/connectors?instagram_connected=true
   ```

7. **Frontend should:**
   - Detect the `instagram_connected=true` parameter
   - Call `GET /connectors/accounts/` to fetch the connected account
   - Display it in the UI

---

## Complete Testing Flow

### With OAuth (Real Test):

```bash
# 1. Open in browser
http://localhost:8000/connectors/instagram/login/

# 2. Complete OAuth, get redirected to:
http://localhost:3000/dashboard/connectors?instagram_connected=true

# 3. In browser DevTools, get session cookie

# 4. Test with curl:
SESSION_ID="your_session_id_from_browser"
curl -H "Cookie: sessionid=$SESSION_ID" http://localhost:8000/connectors/accounts/
curl -H "Cookie: sessionid=$SESSION_ID" http://localhost:8000/messaging/conversations/
```

### Without OAuth (Mock Test):

If you create the test session endpoint:

```bash
# 1. Create test session
curl -c cookies.txt http://localhost:8000/connectors/test/create-session/

# 2. Use session for all requests
curl -b cookies.txt http://localhost:8000/connectors/accounts/
curl -b cookies.txt http://localhost:8000/messaging/conversations/
curl -b cookies.txt http://localhost:8000/knowledge/bases/

# 3. Upload knowledge
curl -b cookies.txt -X POST http://localhost:8000/knowledge/upload/website/ \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

---

## Frontend Integration

Your frontend needs to:

1. **Include credentials in fetch:**
   ```typescript
   fetch('http://localhost:8000/connectors/accounts/', {
     credentials: 'include' // This sends cookies!
   })
   ```

2. **Handle OAuth redirect:**
   ```typescript
   useEffect(() => {
     const params = new URLSearchParams(window.location.search)
     if (params.get('instagram_connected') === 'true') {
       // Fetch connected accounts
       loadAccounts()
     }
   }, [])
   ```

3. **Call APIs with credentials:**
   ```typescript
   async function loadAccounts() {
     const response = await fetch('http://localhost:8000/connectors/accounts/', {
       credentials: 'include'
     })
     const data = await response.json()
     setAccounts(data.accounts)
   }
   ```

---

## Summary

**Why 401 errors:**
- Endpoints need `session_id` to know which user's data to return
- cURL by default doesn't send cookies

**Solutions:**
1. ✅ Complete OAuth in browser → Get session cookie → Use in cURL
2. ✅ Create test endpoint to generate session
3. ✅ Use `-c` to save cookies and `-b` to send them in cURL

**After OAuth redirect:**
- Backend redirects to: `http://localhost:3000/dashboard/connectors?instagram_connected=true`
- Frontend should detect this and call `/connectors/accounts/` to fetch the account
- All future API calls need `credentials: 'include'` to send session cookies

Let me know which solution you want to use!

