from types import SimpleNamespace

from django.contrib import admin
from django.http import HttpResponse
from rest_framework.throttling import ScopedRateThrottle


class IpRateThrottle(ScopedRateThrottle):
    """Count by IP address even for logged-in users.

    DRF counts logged-in users per account, so someone could register several
    accounts and get a fresh allowance of password guesses with each one.
    """

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


def admin_login(request):
    view = SimpleNamespace(throttle_scope="login")
    if request.method == "POST" and not IpRateThrottle().allow_request(request, view):
        return HttpResponse("Too many attempts. Try again in a minute.", status=429)
    return admin.site.login(request)
