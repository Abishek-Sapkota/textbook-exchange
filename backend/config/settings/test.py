import os

from .base import *  # noqa: F403
from .base import DATABASES

SECRET_KEY = "test-only-not-a-secret-but-long-enough"
# Lets several test runs share one Postgres server without clashing.
DATABASES["default"]["TEST"] = {"NAME": "test_exchange_" + os.getenv("TEST_DB_SUFFIX", "main")}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
