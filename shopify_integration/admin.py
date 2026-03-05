from django.contrib import admin
from .models import ShopifyStoreConnection, ShopifyOAuthState


@admin.register(ShopifyStoreConnection)
class ShopifyStoreConnectionAdmin(admin.ModelAdmin):
    list_display = ['shop_domain', 'shop_name', 'session_id', 'is_active', 'installed_at', 'updated_at']
    list_filter = ['is_active']
    search_fields = ['shop_domain', 'shop_name', 'session_id']
    readonly_fields = ['installed_at', 'updated_at']


@admin.register(ShopifyOAuthState)
class ShopifyOAuthStateAdmin(admin.ModelAdmin):
    list_display = ['state', 'shop_domain', 'session_id', 'used', 'created_at', 'expires_at']
    list_filter = ['used']
    search_fields = ['shop_domain', 'session_id']
    readonly_fields = ['created_at']
