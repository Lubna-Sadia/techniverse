from .base import *

DEBUG = True
ALLOWED_HOSTS = ['*']

# Show emails in console during dev
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
