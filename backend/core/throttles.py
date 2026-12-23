"""Limits shared by the public endpoints (the rest of the throttling comes in PR F)."""

from rest_framework.throttling import SimpleRateThrottle


class PerIPThrottle(SimpleRateThrottle):
    """Per IP, logged in or not. The IP comes from REMOTE_ADDR, or from X-Forwarded-For only
    as far as NUM_PROXIES trusted proxies say, so a client can't make up a new one each time."""

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class PerUserThrottle(SimpleRateThrottle):
    """Per logged-in account, for actions that send an email."""

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None
        return self.cache_format % {'scope': self.scope, 'ident': request.user.pk}
