"""
WSGI config for detecting_fake_review project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/3.1/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'detecting_fake_review.settings')

application = get_wsgi_application()
try:
	# Preload transformer pipelines into process memory to avoid on-demand downloads
	# and initialization latency. This runs once per worker process.
	# Only preload if enabled via settings / environment variable.
	from django.conf import settings
	if getattr(settings, 'USE_TRANSFORMERS', True):
		from review.transformers_utils import preload_pipelines
		preload_pipelines()
except Exception:
	# If transformers or utilities aren't available, continue silently.
	pass
