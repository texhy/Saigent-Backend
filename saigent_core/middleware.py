"""
Custom middleware for development - allows ngrok domains
"""
from django.utils.deprecation import MiddlewareMixin
from django.core.exceptions import DisallowedHost
from django.conf import settings


class AllowNgrokHostMiddleware(MiddlewareMixin):
    """
    Middleware to allow ngrok domains in development
    
    This works around Django's ALLOWED_HOSTS by validating ngrok domains
    before Django's host validation
    """
    def process_request(self, request):
        host = request.get_host().split(':')[0]
        
        # Allow ngrok domains (bypass ALLOWED_HOSTS check)
        if host.endswith('.ngrok-free.app') or host.endswith('.ngrok.io'):
            # Mark as valid host
            request._ngrok_allowed = True
            # Add to ALLOWED_HOSTS temporarily if not already there
            if host not in settings.ALLOWED_HOSTS:
                settings.ALLOWED_HOSTS.append(host)
        
        return None

