"""Rate limits. Counts live in the cache (a PostgreSQL table, see CACHES in settings), so every
server process shares them and a deploy doesn't reset them."""

import ipaddress

from django.utils.crypto import salted_hmac
from rest_framework.throttling import SimpleRateThrottle


def visitor(ident):
    """IPv6 homes and phones get a whole /64 of addresses: count it as one visitor, or changing
    the address would give a fresh limit each time. IPv4 written as IPv6 stays one IPv4.

    Anything that is not an IP (a badly set proxy passing along what the visitor wrote) shares
    one count, so a made-up value never gets a fresh limit."""
    try:
        address = ipaddress.ip_address(ident)
    except ValueError:
        return 'not-an-ip'
    if address.version == 4:
        return str(address)
    if address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(ipaddress.ip_network(f'{address}/64', strict=False))


class PerIPThrottle(SimpleRateThrottle):
    """Per visitor, logged in or not. The IP comes from REMOTE_ADDR, or from X-Forwarded-For only
    as far as NUM_PROXIES trusted proxies say, so a client can't make up a new one each time."""

    def get_ident(self, request):
        return visitor(super().get_ident(request))

    def get_cache_key(self, request, view):
        # A fingerprint, like the email: the cache never keeps the visitor's IP (Ley 1581)
        ident = salted_hmac('throttle.ip', self.get_ident(request)).hexdigest()
        return self.cache_format % {'scope': self.scope, 'ident': ident}

    def allow_request(self, request, view):
        allowed = super().allow_request(request, view)
        if not allowed:
            request.stopped_by_ip_limit = True  # read by PerEmailThrottle
        return allowed


class PerEmailThrottle(SimpleRateThrottle):
    """Per account email in the request, whoever sends it and from wherever.

    Uppercased the way the database compares emails (email__iexact), so lookalike letters that
    reach the same account ("ı" for "i") share its count. Keyed by an HMAC with SECRET_KEY: the
    cache never holds anything that leads back to the email."""

    def allow_request(self, request, view):
        # DRF checks every limit even after one said no. A visitor already stopped by IP (list
        # PerIPThrottle first) stores nothing here: otherwise thousands of made-up emails could
        # fill the cache until it throws away everyone's counts.
        if getattr(request, 'stopped_by_ip_limit', False):
            return True
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        email = request.data.get('email') if isinstance(request.data, dict) else None
        if not isinstance(email, str) or not email.strip():
            return None  # the view refuses it anyway
        return self.key_for(email)

    def key_for(self, email):
        ident = salted_hmac(f'throttle.{self.scope}', email.strip().upper()).hexdigest()
        return self.cache_format % {'scope': self.scope, 'ident': ident}


class PerUserThrottle(SimpleRateThrottle):
    """Per logged-in account, for actions that send an email."""

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None
        return self.cache_format % {'scope': self.scope, 'ident': request.user.pk}
