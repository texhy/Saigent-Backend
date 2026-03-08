"""
URL configuration for saigent_core project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from .views import api_root

urlpatterns = [
    path('', api_root, name='api-root'),
    path('admin/', admin.site.urls),
    path('auth/', include('onboarding.urls')),
    path('onboarding/', include('onboarding.urls')),
    path('connectors/', include('connectors.urls')),
    path('messaging/', include('messaging.urls')),
    path('knowledge/', include('knowledge.urls')),
    path('shopify/', include('shopify_integration.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
