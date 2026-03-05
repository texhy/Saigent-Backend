from django.urls import path
from . import views

app_name = 'shopify_integration'

urlpatterns = [
    # OAuth flow
    path('connect', views.shopify_connect, name='shopify-connect'),
    path('callback', views.shopify_callback, name='shopify-callback'),

    # Connection management
    path('status', views.shopify_status, name='shopify-status'),
    path('disconnect', views.shopify_disconnect, name='shopify-disconnect'),

    # Product APIs (Phase 3)
    path('products/search', views.product_search, name='product-search'),
    path('products/details', views.product_details, name='product-details'),

    # Location APIs (Phase 3)
    path('locations/list', views.locations_list, name='locations-list'),

    # Draft Order APIs (Phase 4)
    path('draft-orders/create', views.draft_order_create, name='draft-order-create'),
    path('draft-orders/invoice', views.draft_order_invoice, name='draft-order-invoice'),
]
