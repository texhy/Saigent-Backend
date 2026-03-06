import uuid
from django.db import models
from django.contrib.auth.hashers import make_password, check_password


class Business(models.Model):
    """
    Stores a registered business.
    Each business gets a unique session_id used across the platform
    to scope connected accounts, knowledge bases, conversations, etc.
    """

    BUSINESS_TYPE_CHOICES = [
        ('ecommerce', 'Ecommerce (Shopify)'),
        ('service', 'Service-based'),
    ]

    id = models.AutoField(primary_key=True)
    session_id = models.CharField(
        max_length=255,
        unique=True,
        db_index=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Unique identifier used across the platform to scope this business's data",
    )
    business_type = models.CharField(max_length=20, choices=BUSINESS_TYPE_CHOICES)
    business_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    shopify_store_domain = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text="e.g. storename.myshopify.com — only for ecommerce businesses",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'businesses'
        verbose_name_plural = 'businesses'
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['business_type']),
        ]

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def verify_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return f"{self.business_name} ({self.get_business_type_display()})"
