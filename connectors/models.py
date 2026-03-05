from django.db import models
from cryptography.fernet import Fernet
from django.conf import settings


class ConnectedAccount(models.Model):
    """Model for storing connected social media accounts"""
    
    PLATFORM_CHOICES = [
        ('instagram', 'Instagram'),
        ('messenger', 'Facebook Messenger'),
    ]
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('disconnected', 'Disconnected'),
        ('error', 'Error'),
    ]
    
    id = models.AutoField(primary_key=True)
    session_id = models.CharField(max_length=255, db_index=True)
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    page_id = models.CharField(max_length=255)
    page_name = models.CharField(max_length=255)
    access_token_encrypted = models.BinaryField()
    token_expires_at = models.DateTimeField(null=True, blank=True)
    instagram_id = models.CharField(max_length=255, null=True, blank=True, help_text="App-scoped Instagram ID (from /me?id)")
    instagram_user_id = models.CharField(max_length=255, null=True, blank=True, db_index=True, help_text="Instagram Professional Account ID (user_id from /me?fields=user_id) - used by webhooks")
    instagram_username = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'connected_accounts'
        indexes = [
            models.Index(fields=['session_id', 'platform']),
            models.Index(fields=['page_id']),
        ]
        unique_together = [['page_id', 'platform']]
    
    def set_access_token(self, token):
        """Encrypt and store access token"""
        encryption_key = settings.ENCRYPTION_KEY
        if isinstance(encryption_key, str):
            encryption_key = encryption_key.encode()
        f = Fernet(encryption_key)
        self.access_token_encrypted = f.encrypt(token.encode())
    
    def get_access_token(self):
        """Decrypt and return access token"""
        if not self.access_token_encrypted:
            raise ValueError(f"No access token stored for account {self.id} ({self.page_name}). Please reconnect the account.")
        
        encryption_key = settings.ENCRYPTION_KEY
        if isinstance(encryption_key, str):
            encryption_key = encryption_key.encode()
        f = Fernet(encryption_key)
        
        # Handle both bytes and memoryview (from database)
        token_data = self.access_token_encrypted
        if isinstance(token_data, memoryview):
            token_data = bytes(token_data)
        
        return f.decrypt(token_data).decode()
    
    def __str__(self):
        return f"{self.platform} - {self.page_name} ({self.status})"
