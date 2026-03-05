"""
Shopify Admin API client using GraphQL.
Handles authenticated requests, error handling, and rate-limit awareness.
"""

import requests
import logging
from django.conf import settings

logger = logging.getLogger(__name__)


class ShopifyAPIError(Exception):
    """Raised when a Shopify API call fails (HTTP or GraphQL-level error)."""

    def __init__(self, message, status_code=None, errors=None):
        super().__init__(message)
        self.status_code = status_code
        self.errors = errors or []


class ShopifyClient:
    """
    Lightweight Shopify Admin API client.

    Usage:
        client = ShopifyClient("store.myshopify.com", access_token)
        data = client.graphql('{ shop { name } }')
        print(data['shop']['name'])
    """

    def __init__(self, shop_domain: str, access_token: str):
        self.shop_domain = shop_domain
        self.access_token = access_token
        self.api_version = getattr(settings, 'SHOPIFY_API_VERSION', '2026-01')
        self.base_url = f"https://{shop_domain}/admin/api/{self.api_version}"
        self.graphql_url = f"{self.base_url}/graphql.json"

    # ------------------------------------------------------------------
    # GraphQL
    # ------------------------------------------------------------------

    def graphql(self, query: str, variables: dict | None = None) -> dict:
        """
        Execute a GraphQL query/mutation against the Shopify Admin API.

        Args:
            query: GraphQL query or mutation string.
            variables: Optional dict of GraphQL variables.

        Returns:
            The ``data`` portion of the GraphQL response.

        Raises:
            ShopifyAPIError: On HTTP errors or GraphQL-level ``errors``.
        """
        payload = {"query": query}
        if variables:
            payload["variables"] = variables

        headers = {
            "Content-Type": "application/json",
            "X-Shopify-Access-Token": self.access_token,
        }

        try:
            resp = requests.post(
                self.graphql_url,
                json=payload,
                headers=headers,
                timeout=30,
            )
        except requests.RequestException as exc:
            logger.error(f"Shopify request failed for {self.shop_domain}: {exc}")
            raise ShopifyAPIError(f"HTTP request failed: {exc}") from exc

        # --- HTTP-level errors ---
        if resp.status_code == 401:
            raise ShopifyAPIError(
                "Shopify access token is invalid or expired. Please reconnect the store.",
                status_code=401,
            )
        if resp.status_code == 402:
            raise ShopifyAPIError(
                "Shopify store is frozen or payment required.",
                status_code=402,
            )
        if resp.status_code == 403:
            raise ShopifyAPIError(
                "Missing required scopes for this operation.",
                status_code=403,
            )
        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "?")
            raise ShopifyAPIError(
                f"Rate limited by Shopify. Retry after {retry_after}s.",
                status_code=429,
            )
        if not resp.ok:
            raise ShopifyAPIError(
                f"Shopify API HTTP {resp.status_code}: {resp.text[:500]}",
                status_code=resp.status_code,
            )

        # --- Parse JSON body ---
        body = resp.json()

        # --- GraphQL-level errors ---
        if "errors" in body:
            gql_errors = body["errors"]
            # errors can be a list of dicts or a single string
            if isinstance(gql_errors, list):
                messages = [e.get("message", str(e)) for e in gql_errors]
            else:
                messages = [str(gql_errors)]

            error_msg = "; ".join(messages)
            logger.error(f"Shopify GraphQL errors for {self.shop_domain}: {error_msg}")
            raise ShopifyAPIError(
                f"GraphQL error: {error_msg}",
                errors=messages,
            )

        # --- userErrors inside a mutation response ---
        data = body.get("data", {})
        for key, val in data.items():
            if isinstance(val, dict) and "userErrors" in val:
                user_errors = val["userErrors"]
                if user_errors:
                    messages = [
                        f"{e.get('field', ['?'])} — {e.get('message', str(e))}"
                        for e in user_errors
                    ]
                    error_msg = "; ".join(messages)
                    logger.warning(f"Shopify userErrors in {key}: {error_msg}")
                    raise ShopifyAPIError(
                        f"Shopify user error: {error_msg}",
                        errors=messages,
                    )

        return data

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def get_shop_name(self) -> str:
        """Fetch the store's friendly name via GraphQL."""
        data = self.graphql("{ shop { name } }")
        return data["shop"]["name"]

    def test_connection(self) -> dict:
        """
        Quick health-check: returns shop name + available scopes.
        Raises ShopifyAPIError if the token is invalid.
        """
        data = self.graphql("{ shop { name myshopifyDomain } }")
        return data["shop"]

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------

    def search_products(self, query_text: str, first: int = 5) -> list[dict]:
        """
        Search products by text query.
        Returns list of products with id, title, image, variants.
        """
        gql = """
        query SearchProducts($query: String!, $first: Int!) {
          products(first: $first, query: $query) {
            edges {
              node {
                id
                title
                handle
                status
                onlineStoreUrl
                featuredImage {
                  url
                  altText
                }
                variants(first: 10) {
                  edges {
                    node {
                      id
                      title
                      price
                      sku
                      availableForSale
                      inventoryQuantity
                    }
                  }
                }
                totalInventory
              }
            }
          }
        }
        """
        data = self.graphql(gql, {"query": query_text, "first": min(first, 25)})
        products = []
        for edge in data.get("products", {}).get("edges", []):
            node = edge["node"]
            node["variants"] = [v["node"] for v in node.get("variants", {}).get("edges", [])]
            products.append(node)
        return products

    def get_product_details(self, product_id: str) -> dict:
        """
        Fetch full product details by global ID.
        Returns product with all variants, options, inventory.
        """
        gql = """
        query ProductDetails($id: ID!) {
          product(id: $id) {
            id
            title
            handle
            descriptionHtml
            status
            onlineStoreUrl
            featuredImage {
              url
              altText
            }
            images(first: 10) {
              edges {
                node {
                  url
                  altText
                }
              }
            }
            options {
              id
              name
              values
            }
            variants(first: 100) {
              edges {
                node {
                  id
                  title
                  price
                  compareAtPrice
                  sku
                  barcode
                  availableForSale
                  inventoryQuantity
                  selectedOptions {
                    name
                    value
                  }
                  image {
                    url
                    altText
                  }
                }
              }
            }
            totalInventory
            vendor
            productType
            tags
            createdAt
            updatedAt
          }
        }
        """
        data = self.graphql(gql, {"id": product_id})
        product = data.get("product")
        if not product:
            raise ShopifyAPIError(f"Product not found: {product_id}", status_code=404)
        # Flatten edges
        product["variants"] = [v["node"] for v in product.get("variants", {}).get("edges", [])]
        product["images"] = [i["node"] for i in product.get("images", {}).get("edges", [])]
        return product

    # ------------------------------------------------------------------
    # Locations
    # ------------------------------------------------------------------

    def list_locations(self) -> list[dict]:
        """
        List all active fulfillment locations.
        """
        gql = """
        {
          locations(first: 50) {
            edges {
              node {
                id
                name
                isActive
                address {
                  address1
                  address2
                  city
                  province
                  country
                  zip
                }
                fulfillmentService {
                  serviceName
                }
              }
            }
          }
        }
        """
        data = self.graphql(gql)
        return [e["node"] for e in data.get("locations", {}).get("edges", [])]

    # ------------------------------------------------------------------
    # Draft Orders
    # ------------------------------------------------------------------

    def create_draft_order(
        self,
        line_items: list[dict],
        customer_email: str | None = None,
        note: str | None = None,
        reserve_minutes: int | None = None,
    ) -> dict:
        """
        Create a draft order.

        Args:
            line_items: List of {"variant_id": "gid://...", "quantity": N}
            customer_email: Optional buyer email.
            note: Optional order note.
            reserve_minutes: Optional inventory reservation (minutes).

        Returns:
            The created draft order dict.
        """
        gql = """
        mutation DraftOrderCreate($input: DraftOrderInput!) {
          draftOrderCreate(input: $input) {
            draftOrder {
              id
              name
              status
              totalPriceSet {
                shopMoney {
                  amount
                  currencyCode
                }
              }
              lineItems(first: 50) {
                edges {
                  node {
                    id
                    title
                    quantity
                    originalUnitPriceSet {
                      shopMoney {
                        amount
                        currencyCode
                      }
                    }
                    variant {
                      id
                      title
                    }
                  }
                }
              }
              invoiceUrl
              createdAt
            }
            userErrors {
              field
              message
            }
          }
        }
        """
        # Build line items input
        gql_line_items = []
        for item in line_items:
            li = {
                "variantId": item["variant_id"],
                "quantity": item.get("quantity", 1),
            }
            gql_line_items.append(li)

        draft_input: dict = {"lineItems": gql_line_items}

        if customer_email:
            draft_input["email"] = customer_email
        if note:
            draft_input["note"] = note
        if reserve_minutes:
            from datetime import datetime, timedelta, timezone
            reserve_until = datetime.now(timezone.utc) + timedelta(minutes=reserve_minutes)
            draft_input["reserveInventoryUntil"] = reserve_until.isoformat()

        data = self.graphql(gql, {"input": draft_input})
        draft_order = data.get("draftOrderCreate", {}).get("draftOrder")
        if draft_order:
            # Flatten line item edges
            draft_order["lineItems"] = [
                e["node"]
                for e in draft_order.get("lineItems", {}).get("edges", [])
            ]
        return draft_order

    def send_draft_order_invoice(
        self,
        draft_order_id: str,
        to_email: str | None = None,
        custom_message: str | None = None,
    ) -> str:
        """
        Send an invoice for a draft order (generates checkout link).

        Returns:
            The invoice URL / checkout link.
        """
        gql = """
        mutation DraftOrderInvoiceSend($id: ID!, $email: EmailInput) {
          draftOrderInvoiceSend(id: $id, email: $email) {
            draftOrder {
              id
              invoiceUrl
              status
            }
            userErrors {
              field
              message
            }
          }
        }
        """
        variables: dict = {"id": draft_order_id}

        if to_email or custom_message:
            email_input = {}
            if to_email:
                email_input["to"] = to_email
            if custom_message:
                email_input["customMessage"] = custom_message
            variables["email"] = email_input

        data = self.graphql(gql, variables)
        draft_order = data.get("draftOrderInvoiceSend", {}).get("draftOrder", {})
        return draft_order.get("invoiceUrl", "")
