"""
Shopify Integration Views — OAuth flow + connection management.
"""
import re
import hmac
import hashlib
import secrets
import requests
from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import redirect
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .models import ShopifyStoreConnection, ShopifyOAuthState
from .shopify_client import ShopifyClient, ShopifyAPIError

import logging

logger = logging.getLogger(__name__)

# Regex: lowercase letters, digits, hyphens, ending with .myshopify.com
SHOP_DOMAIN_RE = re.compile(r'^[a-z0-9][a-z0-9\-]*\.myshopify\.com$')


# ──────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────

def _get_or_create_session_id(request):
    """Return existing session_id or create one (same pattern as connectors)."""
    sid = request.session.get('session_id')
    if not sid:
        sid = secrets.token_hex(16)
        request.session['session_id'] = sid
        request.session.save()
    return sid


def _validate_shop_domain(shop: str | None) -> str | None:
    """
    Normalise and validate the shop domain.
    Returns the cleaned domain or None if invalid.
    """
    if not shop:
        return None
    shop = shop.strip().lower()
    # Allow shorthand "storename" → "storename.myshopify.com"
    if not shop.endswith('.myshopify.com'):
        shop = f"{shop}.myshopify.com"
    if not SHOP_DOMAIN_RE.match(shop):
        return None
    return shop


def _verify_hmac(query_params: dict) -> bool:
    """
    Verify the HMAC signature Shopify sends on the callback.
    Uses constant-time comparison to prevent timing attacks.
    """
    received_hmac = query_params.get('hmac', '')
    if not received_hmac:
        return False

    # Build the message from all params *except* hmac and signature
    filtered = {
        k: v for k, v in sorted(query_params.items())
        if k not in ('hmac', 'signature')
    }
    message = urlencode(filtered)

    secret = settings.SHOPIFY_API_SECRET
    if isinstance(secret, str):
        secret = secret.encode('utf-8')

    computed = hmac.new(
        secret,
        message.encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(computed, received_hmac)


# ──────────────────────────────────────────────────────────────────────
# OAuth Endpoints
# ──────────────────────────────────────────────────────────────────────

@api_view(['GET'])
def shopify_connect(request):
    """
    GET /shopify/connect?shop=store.myshopify.com

    1. Validate shop domain
    2. Generate secure random state
    3. Persist ShopifyOAuthState record
    4. Redirect to Shopify's authorize URL
    """
    raw_shop = request.query_params.get('shop', '')
    shop = _validate_shop_domain(raw_shop)
    if not shop:
        return Response(
            {"error": "Invalid shop domain. Expected format: storename.myshopify.com"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    session_id = _get_or_create_session_id(request)

    # Generate cryptographically secure state token
    state = secrets.token_urlsafe(32)

    # Persist state for validation in callback
    ShopifyOAuthState.objects.create(
        session_id=session_id,
        shop_domain=shop,
        state=state,
    )
    logger.info(f"Shopify OAuth initiated for shop={shop}, session={session_id}")

    # Build redirect URI
    redirect_uri = f"{settings.APP_BASE_URL}{settings.SHOPIFY_OAUTH_REDIRECT_PATH}"

    authorize_url = (
        f"https://{shop}/admin/oauth/authorize?"
        + urlencode({
            "client_id": settings.SHOPIFY_API_KEY,
            "scope": settings.SHOPIFY_SCOPES,
            "redirect_uri": redirect_uri,
            "state": state,
        })
    )

    return redirect(authorize_url)


@api_view(['GET'])
def shopify_callback(request):
    """
    GET /shopify/callback?code=...&hmac=...&shop=...&state=...&timestamp=...

    1. Verify HMAC (critical security check)
    2. Validate state (not expired, not used)
    3. Exchange authorisation code for a permanent access token
    4. Save / update ShopifyStoreConnection
    5. Test the connection with { shop { name } }
    6. Redirect to the frontend with success param
    """
    params = request.query_params.dict()
    code = params.get('code')
    shop = params.get('shop')
    state = params.get('state')

    # --- Basic param check ---
    if not all([code, shop, state]):
        logger.warning("Shopify callback missing required params")
        return Response(
            {"error": "Missing required parameters (code, shop, state)"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # --- 1. HMAC verification ---
    if not _verify_hmac(params):
        logger.warning(f"Shopify HMAC verification failed for shop={shop}")
        return Response(
            {"error": "HMAC verification failed — request may have been tampered with"},
            status=status.HTTP_403_FORBIDDEN,
        )

    # --- 2. State validation ---
    try:
        oauth_state = ShopifyOAuthState.objects.get(state=state)
    except ShopifyOAuthState.DoesNotExist:
        logger.warning(f"Shopify OAuth state not found: {state[:20]}...")
        return Response(
            {"error": "Invalid or unknown state parameter"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not oauth_state.is_valid:
        reason = "already used" if oauth_state.used else "expired"
        logger.warning(f"Shopify OAuth state {reason} for shop={shop}")
        return Response(
            {"error": f"OAuth state is {reason}. Please try connecting again."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Mark state as used immediately (one-time use)
    oauth_state.used = True
    oauth_state.save(update_fields=['used'])

    session_id = oauth_state.session_id

    # --- 3. Exchange code for access token ---
    token_url = f"https://{shop}/admin/oauth/access_token"
    token_payload = {
        "client_id": settings.SHOPIFY_API_KEY,
        "client_secret": settings.SHOPIFY_API_SECRET,
        "code": code,
    }

    try:
        token_resp = requests.post(token_url, json=token_payload, timeout=15)
        token_resp.raise_for_status()
        token_data = token_resp.json()
    except requests.RequestException as exc:
        logger.error(f"Shopify token exchange failed for {shop}: {exc}")
        return Response(
            {"error": "Failed to exchange authorisation code for access token"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    access_token = token_data.get('access_token')
    granted_scopes = token_data.get('scope', '')

    if not access_token:
        logger.error(f"Shopify token response missing access_token for {shop}: {token_data}")
        return Response(
            {"error": "Shopify did not return an access token"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    # --- 4. Save / update ShopifyStoreConnection ---
    conn, created = ShopifyStoreConnection.objects.update_or_create(
        session_id=session_id,
        shop_domain=shop,
        defaults={
            'scopes': granted_scopes,
            'is_active': True,
        },
    )
    conn.set_access_token(access_token)
    conn.save(update_fields=['access_token_encrypted'])

    action = "Created" if created else "Updated"
    logger.info(f"{action} Shopify connection for {shop} (session={session_id})")

    # --- 5. Test connection: fetch shop name ---
    try:
        client = ShopifyClient(shop, access_token)
        shop_info = client.test_connection()
        shop_name = shop_info.get('name', shop)
        conn.shop_name = shop_name
        conn.save(update_fields=['shop_name'])
        logger.info(f"Shopify store name: {shop_name}")
    except ShopifyAPIError as exc:
        logger.warning(f"Shopify test_connection failed (non-fatal): {exc}")
        # Non-fatal — the token is saved; name can be fetched later.

    # --- 6. Redirect to frontend ---
    frontend_url = f"{settings.FRONTEND_URL}?shopify_connected=true&shop={shop}"
    logger.info(f"Shopify connection successful, redirecting to {frontend_url}")
    return redirect(frontend_url)


# ──────────────────────────────────────────────────────────────────────
# Authenticated client helper
# ──────────────────────────────────────────────────────────────────────

def _get_authenticated_client(request, shop_domain: str):
    """
    Return (ShopifyClient, error_response).
    Verifies that shop_domain belongs to the caller's session.
    If invalid, error_response is a DRF Response; otherwise it is None.
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return None, Response(
            {"error": "No session found"},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        conn = ShopifyStoreConnection.objects.get(
            session_id=session_id,
            shop_domain=shop_domain,
            is_active=True,
        )
    except ShopifyStoreConnection.DoesNotExist:
        return None, Response(
            {"error": f"No active Shopify connection for {shop_domain} in this session"},
            status=status.HTTP_404_NOT_FOUND,
        )

    access_token = conn.get_access_token()
    client = ShopifyClient(shop_domain, access_token)
    return client, None


# ──────────────────────────────────────────────────────────────────────
# Connection management
# ──────────────────────────────────────────────────────────────────────

@api_view(['GET'])
def shopify_status(request):
    """Return Shopify connection status for the current session."""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)

    connections = ShopifyStoreConnection.objects.filter(
        session_id=session_id,
        is_active=True,
    ).values('id', 'shop_domain', 'shop_name', 'scopes', 'installed_at', 'updated_at')

    return Response({
        "connected": len(connections) > 0,
        "stores": list(connections),
    })


@api_view(['POST'])
def shopify_disconnect(request):
    """Disconnect a Shopify store."""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)

    shop_domain = request.data.get('shop_domain')
    if not shop_domain:
        return Response({"error": "shop_domain is required"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        conn = ShopifyStoreConnection.objects.get(
            session_id=session_id,
            shop_domain=shop_domain,
            is_active=True,
        )
        conn.is_active = False
        conn.save(update_fields=['is_active'])
        logger.info(f"Disconnected Shopify store {shop_domain} for session {session_id}")
        return Response({"status": "disconnected", "shop_domain": shop_domain})
    except ShopifyStoreConnection.DoesNotExist:
        return Response(
            {"error": f"No active Shopify connection found for {shop_domain}"},
            status=status.HTTP_404_NOT_FOUND,
        )


# ──────────────────────────────────────────────────────────────────────
# Phase 3 — Product & Location APIs
# ──────────────────────────────────────────────────────────────────────

@api_view(['POST'])
def product_search(request):
    """
    POST /shopify/products/search
    Body: { "shop_domain": "...", "query_text": "shirt", "first": 5 }
    """
    shop_domain = request.data.get('shop_domain')
    query_text = request.data.get('query_text', '')
    first = request.data.get('first', 5)

    if not shop_domain:
        return Response({"error": "shop_domain is required"}, status=status.HTTP_400_BAD_REQUEST)
    if not query_text:
        return Response({"error": "query_text is required"}, status=status.HTTP_400_BAD_REQUEST)

    client, err = _get_authenticated_client(request, shop_domain)
    if err:
        return err

    try:
        products = client.search_products(query_text, first=int(first))
        return Response({"products": products, "count": len(products)})
    except ShopifyAPIError as exc:
        logger.error(f"Product search failed for {shop_domain}: {exc}")
        return Response(
            {"error": str(exc)},
            status=status.HTTP_502_BAD_GATEWAY,
        )


@api_view(['POST'])
def product_details(request):
    """
    POST /shopify/products/details
    Body: { "shop_domain": "...", "product_id": "gid://shopify/Product/123" }
    """
    shop_domain = request.data.get('shop_domain')
    product_id = request.data.get('product_id')

    if not shop_domain:
        return Response({"error": "shop_domain is required"}, status=status.HTTP_400_BAD_REQUEST)
    if not product_id:
        return Response({"error": "product_id is required"}, status=status.HTTP_400_BAD_REQUEST)

    client, err = _get_authenticated_client(request, shop_domain)
    if err:
        return err

    try:
        product = client.get_product_details(product_id)
        return Response({"product": product})
    except ShopifyAPIError as exc:
        logger.error(f"Product details failed for {shop_domain}: {exc}")
        sc = exc.status_code or 502
        return Response({"error": str(exc)}, status=sc)


@api_view(['POST'])
def locations_list(request):
    """
    POST /shopify/locations/list
    Body: { "shop_domain": "..." }
    """
    shop_domain = request.data.get('shop_domain')

    if not shop_domain:
        return Response({"error": "shop_domain is required"}, status=status.HTTP_400_BAD_REQUEST)

    client, err = _get_authenticated_client(request, shop_domain)
    if err:
        return err

    try:
        locations = client.list_locations()
        return Response({"locations": locations, "count": len(locations)})
    except ShopifyAPIError as exc:
        logger.error(f"Locations list failed for {shop_domain}: {exc}")
        return Response(
            {"error": str(exc)},
            status=status.HTTP_502_BAD_GATEWAY,
        )


# ──────────────────────────────────────────────────────────────────────
# Phase 4 — Draft Orders & Checkout
# ──────────────────────────────────────────────────────────────────────

@api_view(['POST'])
def draft_order_create(request):
    """
    POST /shopify/draft-orders/create
    Body: {
      "shop_domain": "store.myshopify.com",
      "line_items": [
        {"variant_id": "gid://shopify/ProductVariant/123", "quantity": 2}
      ],
      "customer_email": "customer@example.com",  // optional
      "note": "Order from Instagram chat",        // optional
      "reserve_minutes": 30                       // optional
    }
    """
    shop_domain = request.data.get('shop_domain')
    line_items = request.data.get('line_items')

    if not shop_domain:
        return Response({"error": "shop_domain is required"}, status=status.HTTP_400_BAD_REQUEST)
    if not line_items or not isinstance(line_items, list):
        return Response(
            {"error": "line_items is required and must be a list"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Validate each line item
    for idx, item in enumerate(line_items):
        if not item.get('variant_id'):
            return Response(
                {"error": f"line_items[{idx}].variant_id is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    client, err = _get_authenticated_client(request, shop_domain)
    if err:
        return err

    try:
        draft_order = client.create_draft_order(
            line_items=line_items,
            customer_email=request.data.get('customer_email'),
            note=request.data.get('note'),
            reserve_minutes=request.data.get('reserve_minutes'),
        )
        logger.info(f"Draft order created on {shop_domain}: {draft_order.get('id')}")
        return Response({"draft_order": draft_order}, status=status.HTTP_201_CREATED)
    except ShopifyAPIError as exc:
        logger.error(f"Draft order creation failed for {shop_domain}: {exc}")
        return Response(
            {"error": str(exc)},
            status=status.HTTP_502_BAD_GATEWAY,
        )


@api_view(['POST'])
def draft_order_invoice(request):
    """
    POST /shopify/draft-orders/invoice
    Body: {
      "shop_domain": "store.myshopify.com",
      "draft_order_id": "gid://shopify/DraftOrder/123",
      "to_email": "customer@example.com",      // optional
      "custom_message": "Complete your order"   // optional
    }
    Returns: { "invoice_url": "https://..." }
    """
    shop_domain = request.data.get('shop_domain')
    draft_order_id = request.data.get('draft_order_id')

    if not shop_domain:
        return Response({"error": "shop_domain is required"}, status=status.HTTP_400_BAD_REQUEST)
    if not draft_order_id:
        return Response({"error": "draft_order_id is required"}, status=status.HTTP_400_BAD_REQUEST)

    client, err = _get_authenticated_client(request, shop_domain)
    if err:
        return err

    try:
        invoice_url = client.send_draft_order_invoice(
            draft_order_id=draft_order_id,
            to_email=request.data.get('to_email'),
            custom_message=request.data.get('custom_message'),
        )
        logger.info(f"Invoice sent for draft order {draft_order_id} on {shop_domain}")
        return Response({
            "invoice_url": invoice_url,
            "draft_order_id": draft_order_id,
        })
    except ShopifyAPIError as exc:
        logger.error(f"Invoice send failed for {shop_domain}: {exc}")
        return Response(
            {"error": str(exc)},
            status=status.HTTP_502_BAD_GATEWAY,
        )
