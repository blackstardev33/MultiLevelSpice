"""ASGI config for the Eagle inspector project."""
import os

from django.core.asgi import get_asgi_application


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "eagle_inspector.settings")

application = get_asgi_application()
