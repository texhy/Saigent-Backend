"""
Development settings for saigent_core project.
"""

from .base import *

DEBUG = True

# Allow localhost and specific ngrok domain
# Update this when your ngrok URL changes!
ALLOWED_HOSTS = [
    'localhost', 
    '127.0.0.1',
    '04c2e3d8b476.ngrok-free.app',  # Old ngrok URL (keep for reference)
    '36c9aa2ddbe0.ngrok-free.app',  # Current ngrok URL
    '9c71-182-184-167-237.ngrok-free.app',
    '0dfc-39-43-135-228.ngrok-free.app',
    'cohesive-noninterceptive-anahi.ngrok-free.dev',
    '6c0c-39-43-135-228.ngrok-free.app'
    
]

# Add development-specific apps
# INSTALLED_APPS += [
#     'django_extensions',  # Optional: useful development tools (install with: pip install django-extensions)
# ]

# Development CORS settings (more permissive)
CORS_ALLOW_ALL_ORIGINS = False  # Keep restrictive even in dev
CORS_ALLOWED_ORIGINS = [
    'http://localhost:3000',
    'http://localhost:3001',
    'http://127.0.0.1:3000',
    'http://127.0.0.1:3001',
    'http://192.168.100.232:3001',
    'https://cohesive-noninterceptive-anahi.ngrok-free.dev',
    'https://6c0c-39-43-135-228.ngrok-free.app'
]
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = [
    'http://localhost:3000',
    'http://localhost:3001',
    'http://127.0.0.1:3000',
    'http://127.0.0.1:3001',
    'http://192.168.100.232:3001',
    'https://cohesive-noninterceptive-anahi.ngrok-free.dev',
    'https://6c0c-39-43-135-228.ngrok-free.app'
]

# Redirect OAuth callbacks (Messenger, Instagram, Shopify) to frontend

# Cross-site cookie settings: frontend (192.168.x) and backend (localhost) are
# different sites, so SameSite=None is required. This needs Secure=True, which
# means the frontend must call the backend via the ngrok HTTPS URL.
SESSION_COOKIE_SAMESITE = 'None'
CSRF_COOKIE_SAMESITE = 'None'

# Logging - more verbose in development
LOGGING['root']['level'] = 'DEBUG'
LOGGING['loggers']['connectors']['level'] = 'DEBUG'
LOGGING['loggers']['messaging']['level'] = 'DEBUG'
LOGGING['loggers']['knowledge']['level'] = 'DEBUG'
LOGGING['loggers']['ai_engine']['level'] = 'DEBUG'

# Email backend for development (console)
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Secure=True is required when SameSite=None (browsers reject None without Secure).
# This works because the frontend calls the backend through the ngrok HTTPS URL.
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

WEBHOOK_VERIFY_TOKEN = 'my_secret_verify_token_12345'

AI_AUTO_SEND_ENABLED = False

# Shopify / encryption: set these in your .env file (see base.py)
# # SHOPIFY_API_KEY = ""  # set in .env
# # SHOPIFY_API_SECRET = ""  # set in .env
# # APP_BASE_URL = ""  # set in .env
# # ENCRYPTION_KEY = ""  # set in .env
