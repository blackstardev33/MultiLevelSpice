"""WSGI config for the Eagle inspector project."""
import os

from django.core.wsgi import get_wsgi_application


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "eagle_inspector.settings")

application = get_wsgi_application()
