# Shopify Integration - Implementation Plan

## Current Architecture Analysis

**Backend:** Django + DRF, PostgreSQL, Celery, Redis  
**Frontend:** Next.js 14 (App Router), TypeScript, Tailwind  
**Auth:** Session-based (session_id stored in Django session)  
**Existing Apps:** `connectors`, `messaging`, `knowledge`, `ai_engine`  
**Pattern:** Similar to Instagram/Messenger OAuth flow in `connectors` app

---

## Phase 1: Backend Foundation (2-3 hours)

### 1.1 Create Shopify App
```bash
cd saigent-backend
python manage.py startapp shopify_integration
```

### 1.2 Database Models
**File:** `shopify_integration/models.py`

- `ShopifyStoreConnection` - Store shop domain, encrypted access token, scopes, merchant link
- `ShopifyOAuthState` - Temporary state storage for OAuth flow (10 min expiry)

**Key fields:**
- Link to `session_id` (same pattern as ConnectedAccount)
- Encrypted token storage using Fernet (reuse existing pattern)
- Shop domain validation

### 1.3 Settings Configuration
**File:** `saigent_core/settings/base.py`

Add:
```python
# Shopify Integration
SHOPIFY_API_KEY = config('SHOPIFY_API_KEY', default='')
SHOPIFY_API_SECRET = config('SHOPIFY_API_SECRET', default='')
SHOPIFY_API_VERSION = '2026-01'
SHOPIFY_SCOPES = 'write_draft_orders,read_draft_orders,read_locations,read_products'
SHOPIFY_OAUTH_REDIRECT_PATH = '/shopify/callback'
```

### 1.4 Register App
**File:** `saigent_core/settings/base.py`
```python
INSTALLED_APPS = [
    # ... existing ...
    'shopify_integration',
]
```

**File:** `saigent_core/urls.py`
```python
urlpatterns = [
    # ... existing ...
    path('shopify/', include('shopify_integration.urls')),
]
```

---

## Phase 2: OAuth Flow (3-4 hours)

### 2.1 Shopify Client Helper
**File:** `shopify_integration/shopify_client.py`

- `ShopifyClient(shop_domain, access_token)` class
- `graphql(query, variables)` method
- Error handling for HTTP + GraphQL errors
- Uses `requests` library

### 2.2 OAuth Endpoints
**File:** `shopify_integration/views.py`

**A) GET `/shopify/connect?shop=store.myshopify.com`**
- Validate shop domain (regex: `^[a-z0-9-]+\.myshopify\.com$`)
- Generate secure random state
- Create `ShopifyOAuthState` record
- Redirect to Shopify authorize URL

**B) GET `/shopify/callback`**
- Verify HMAC (critical security check)
- Validate state (not expired, not used)
- Exchange code for access token
- Save to `ShopifyStoreConnection`
- Test connection with `{ shop { name } }` query
- Return JSON success or redirect to frontend

### 2.3 Security Implementation
- HMAC verification using constant-time comparison
- State expiration (10 minutes)
- One-time state usage
- Shop domain validation

---

## Phase 3: Product & Location APIs (2-3 hours)

### 3.1 Product Search
**POST `/shopify/products/search`**
```json
{
  "shop_domain": "store.myshopify.com",
  "query_text": "shirt",
  "first": 5
}
```
Returns: products with id, title, image, variants

### 3.2 Product Details
**POST `/shopify/products/details`**
```json
{
  "shop_domain": "store.myshopify.com",
  "product_id": "gid://shopify/Product/123"
}
```
Returns: full product with all variants, options, inventory

### 3.3 Locations List
**POST `/shopify/locations/list`**
```json
{
  "shop_domain": "store.myshopify.com"
}
```
Returns: store locations

**Security:** All endpoints verify shop_domain belongs to authenticated session

---

## Phase 4: Draft Orders & Checkout (3-4 hours)

### 4.1 Create Draft Order
**POST `/shopify/draft-orders/create`**
```json
{
  "shop_domain": "store.myshopify.com",
  "line_items": [
    {"variant_id": "gid://shopify/ProductVariant/123", "quantity": 2}
  ],
  "customer_email": "customer@example.com",
  "note": "Order from Instagram chat",
  "reserve_minutes": 30
}
```
Uses: `draftOrderCreate` mutation

### 4.2 Send Invoice (Generate Checkout Link)
**POST `/shopify/draft-orders/invoice`**
```json
{
  "shop_domain": "store.myshopify.com",
  "draft_order_id": "gid://shopify/DraftOrder/123",
  "to_email": "customer@example.com",
  "custom_message": "Complete your order"
}
```
Uses: `draftOrderInvoiceSend` mutation  
Returns: checkout link

---

## Phase 5: Frontend Integration (3-4 hours)

### 5.1 Shopify Connection Page
**File:** `saigent-frontend/app/dashboard/connectors/page.tsx`

Add Shopify card alongside Instagram/Messenger:
- "Connect Shopify" button
- Input for shop domain
- Connection status display
- Disconnect option

### 5.2 Product Browser Component
**File:** `saigent-frontend/components/shopify/product-browser.tsx`

- Search products
- Display with images, variants
- Select variants + quantity
- Add to draft order

### 5.3 Draft Order UI
**File:** `saigent-frontend/components/shopify/draft-order-form.tsx`

- Line items display
- Customer email input
- Generate checkout link button
- Copy link / send via message

### 5.4 Integration with Messaging
**Location:** Inbox conversation view

Add "Create Order" button:
- Opens product browser
- Pre-fills customer info from conversation
- Generates checkout link
- Sends link in message automatically

---

## Phase 6: Testing & Management (1-2 hours)

### 6.1 Management Command
**File:** `shopify_integration/management/commands/shopify_test_connection.py`
```bash
python manage.py shopify_test_connection --shop=store.myshopify.com
```

### 6.2 Admin Interface
**File:** `shopify_integration/admin.py`

Register models for Django admin:
- View connections
- Test GraphQL queries
- Revoke connections

### 6.3 README
**File:** `shopify_integration/README.md`

- Setup instructions
- Environment variables
- Testing steps
- Troubleshooting

---

## Implementation Order

1. **Day 1 Morning:** Phase 1 (Backend Foundation)
2. **Day 1 Afternoon:** Phase 2 (OAuth Flow)
3. **Day 2 Morning:** Phase 3 (Product APIs)
4. **Day 2 Afternoon:** Phase 4 (Draft Orders)
5. **Day 3 Morning:** Phase 5 (Frontend)
6. **Day 3 Afternoon:** Phase 6 (Testing)

---

## Key Files to Create

### Backend (12 files)
```
shopify_integration/
├── __init__.py
├── models.py                    # ShopifyStoreConnection, ShopifyOAuthState
├── views.py                     # OAuth + API endpoints
├── urls.py                      # URL routing
├── serializers.py               # DRF serializers
├── shopify_client.py            # GraphQL client helper
├── admin.py                     # Django admin
├── apps.py                      # App config
├── migrations/
│   └── 0001_initial.py
├── management/
│   └── commands/
│       └── shopify_test_connection.py
└── README.md
```

### Frontend (5 files)
```
saigent-frontend/
├── lib/
│   └── shopify-api.ts           # API client functions
├── components/
│   └── shopify/
│       ├── connect-card.tsx     # Connection UI
│       ├── product-browser.tsx  # Product search/select
│       └── draft-order-form.tsx # Order creation
└── app/dashboard/connectors/
    └── (update existing page.tsx)
```

---

## Environment Variables (.env)

```bash
# Shopify Integration
SHOPIFY_API_KEY=your_api_key_here
SHOPIFY_API_SECRET=your_api_secret_here
SHOPIFY_API_VERSION=2026-01
SHOPIFY_SCOPES=write_draft_orders,read_draft_orders,read_locations,read_products
APP_BASE_URL=https://9c71-182-184-167-237.ngrok-free.app
```

---

## Testing Checklist

- [ ] OAuth flow completes successfully
- [ ] HMAC verification works
- [ ] Token stored encrypted
- [ ] Product search returns results
- [ ] Product details show variants
- [ ] Locations list works
- [ ] Draft order created
- [ ] Checkout link generated
- [ ] Frontend connects store
- [ ] Frontend browses products
- [ ] Frontend creates orders
- [ ] Integration with messaging works

---

## Total Estimated Time: 14-20 hours

**Ready to start implementation?**
