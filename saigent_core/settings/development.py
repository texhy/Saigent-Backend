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
]
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = [
    'http://localhost:3000',
    'http://localhost:3001',
    'http://127.0.0.1:3000',
    'http://127.0.0.1:3001',
    'http://192.168.100.232:3001',
]

# Session cookie settings for cross-origin (localhost:3000 -> localhost:8000)
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'

# Logging - more verbose in development
LOGGING['root']['level'] = 'DEBUG'
LOGGING['loggers']['connectors']['level'] = 'DEBUG'
LOGGING['loggers']['messaging']['level'] = 'DEBUG'
LOGGING['loggers']['knowledge']['level'] = 'DEBUG'
LOGGING['loggers']['ai_engine']['level'] = 'DEBUG'

# Email backend for development (console)
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# Session settings for development
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

WEBHOOK_VERIFY_TOKEN = 'my_secret_verify_token_12345'

AI_AUTO_SEND_ENABLED = False

# Shopify Integration (use .env; base.py already loads via config())
# Override only if needed:




# SHOPIFY_API_KEY = ""  # set in .env
# SHOPIFY_API_SECRET = ""  # set in .env
# APP_BASE_URL = ""  # set in .env

# Stable encryption key for token storage (survives restarts)
# ENCRYPTION_KEY = ""  # set in .env

