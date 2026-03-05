import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone
from cryptography.fernet import Fernet
from datetime import timedelta


class ShopifyStoreConnection(models.Model):
    """
    Stores a connected Shopify store for a SaaS merchant.
    One merchant can connect one Shopify store.
    Access token is encrypted using Fernet (same pattern as ConnectedAccount).
    """

    id = models.AutoField(primary_key=True)
    session_id = models.CharField(
        max_length=255,
        db_index=True,
        help_text="SaaS merchant session ID (same as ConnectedAccount pattern)"
    )
    shop_domain = models.CharField(
        max_length=255,
        help_text="e.g. storename.myshopify.com"
    )
    access_token_encrypted = models.BinaryField(
        null=True,
        blank=True,
        help_text="Fernet-encrypted Shopify Admin API access token"
    )
    scopes = models.TextField(
        blank=True,
        default='',
        help_text="Comma-separated list of granted scopes"
    )
    shop_name = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text="Friendly store name from Shopify"
    )
    is_active = models.BooleanField(default=True)
    installed_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'shopify_store_connections'
        indexes = [
            models.Index(fields=['session_id']),
            models.Index(fields=['shop_domain']),
        ]
        unique_together = [['session_id', 'shop_domain']]

    # ---- Token encryption (reuse ConnectedAccount pattern) ----

    def set_access_token(self, token):
        """Encrypt and store the Shopify access token."""
        encryption_key = settings.ENCRYPTION_KEY
        if isinstance(encryption_key, str):
            encryption_key = encryption_key.encode()
        f = Fernet(encryption_key)
        self.access_token_encrypted = f.encrypt(token.encode())

    def get_access_token(self):
        """Decrypt and return the Shopify access token."""
        if not self.access_token_encrypted:
            raise ValueError(
                f"No access token stored for Shopify connection {self.id} "
                f"({self.shop_domain}). Please reconnect the store."
            )
        encryption_key = settings.ENCRYPTION_KEY
        if isinstance(encryption_key, str):
            encryption_key = encryption_key.encode()
        f = Fernet(encryption_key)

        token_data = self.access_token_encrypted
        if isinstance(token_data, memoryview):
            token_data = bytes(token_data)

        return f.decrypt(token_data).decode()

    def __str__(self):
        status = "active" if self.is_active else "disconnected"
        return f"Shopify - {self.shop_domain} ({status})"


class ShopifyOAuthState(models.Model):
    """
    Temporary record for Shopify OAuth state parameter.
    Expires after 10 minutes. Marked as used after callback.
    """

    id = models.AutoField(primary_key=True)
    session_id = models.CharField(
        max_length=255,
        db_index=True,
        help_text="SaaS merchant session ID"
    )
    shop_domain = models.CharField(
        max_length=255,
        help_text="The shop domain being connected"
    )
    state = models.CharField(
        max_length=255,
        unique=True,
        help_text="Random state string for CSRF protection"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(
        help_text="State expires after this time"
    )
    used = models.BooleanField(default=False)

    class Meta:
        db_table = 'shopify_oauth_states'
        indexes = [
            models.Index(fields=['state']),
            models.Index(fields=['session_id']),
        ]

    def save(self, *args, **kwargs):
        """Auto-set expires_at to 10 minutes from now if not set."""
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(minutes=10)
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at

    @property
    def is_valid(self):
        return not self.used and not self.is_expired

    def __str__(self):
        return f"OAuthState {self.state[:12]}... for {self.shop_domain}"
