import os

from .base import *  # noqa: F403
from .base import REST_FRAMEWORK

SECRET_KEY = os.environ["SECRET_KEY"]
CSRF_TRUSTED_ORIGINS = os.environ["CSRF_TRUSTED_ORIGINS"].split(",")
# Required, because a wrong value makes all visitors share one rate limit or lets them dodge it.
REST_FRAMEWORK["NUM_PROXIES"] = int(os.environ["NUM_PROXIES"])
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 3600
