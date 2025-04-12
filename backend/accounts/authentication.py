from rest_framework.authentication import SessionAuthentication


class CsrfSessionAuthentication(SessionAuthentication):
    """Session auth that also checks CSRF for anonymous requests, for login and register."""

    def authenticate(self, request):
        self.enforce_csrf(request)
        return super().authenticate(request)
