import hashlib
import ipaddress
import logging
import math
import time
import unicodedata

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse, HttpResponseNotFound
from django.utils import timezone


logger = logging.getLogger("core.admin_security")

_DIAGNOSTIC_HEADERS = (
    "HTTP_X_FORWARDED_FOR",
    "HTTP_TRUE_CLIENT_IP",
    "HTTP_CF_CONNECTING_IP",
    "HTTP_FORWARDED",
)
_MAX_PROXY_CHAIN_LENGTH = 20
_CACHE_NAMESPACE = "admin-security:v2"


def _admin_prefix():
    return f"/{settings.ADMIN_URL_PATH.strip('/')}/"


def _parse_ip(raw_value):
    value = str(raw_value or "").strip()
    if not value or "%" in value:
        return None

    try:
        return ipaddress.ip_address(value)
    except ValueError:
        return None


def _networks(setting_name):
    networks = []
    for value in getattr(settings, setting_name, []):
        value = value.strip()
        if value:
            networks.append(ipaddress.ip_network(value, strict=False))
    return networks


def _address_in_networks(address, networks):
    return any(
        address.version == network.version and address in network
        for network in networks
    )


def _mask_ip(ip_value):
    address = _parse_ip(ip_value)
    if address is None:
        return "unknown"
    if address.version == 4:
        octets = str(address).split(".")
        return ".".join((*octets[:3], "x"))
    network = ipaddress.ip_network(f"{address}/48", strict=False)
    return f"{network.network_address.compressed}/48"


def _chain_element_count(raw_value):
    if not raw_value:
        return 0
    return min(len(str(raw_value).split(",")), _MAX_PROXY_CHAIN_LENGTH + 1)


def _parse_forwarded_chain(raw_value):
    if not raw_value:
        return None

    parts = str(raw_value).split(",")
    if not 1 <= len(parts) <= _MAX_PROXY_CHAIN_LENGTH:
        return None

    addresses = []
    for part in parts:
        address = _parse_ip(part)
        if address is None:
            return None
        addresses.append(address)
    return addresses


def _diagnose_client_ip(request, ip_value, method, chain_length):
    if not getattr(settings, "ADMIN_IP_DIAGNOSTICS", False):
        return

    present = ["REMOTE_ADDR"] if request.META.get("REMOTE_ADDR") else []
    present.extend(
        header for header in _DIAGNOSTIC_HEADERS if request.META.get(header)
    )
    logger.info(
        "admin_ip_diagnostic headers=%s detected_ip=%s chain_length=%s method=%s",
        ",".join(present) or "none",
        _mask_ip(ip_value),
        chain_length,
        method,
    )


def _client_ip(request):
    header = getattr(settings, "ADMIN_CLIENT_IP_HEADER", "REMOTE_ADDR")
    remote_address = _parse_ip(request.META.get("REMOTE_ADDR"))

    if header == "REMOTE_ADDR":
        ip_value = str(remote_address) if remote_address is not None else "unknown"
        method = "remote_addr" if remote_address is not None else "invalid_remote_addr"
        _diagnose_client_ip(request, ip_value, method, 0)
        return ip_value

    raw_chain = request.META.get(header, "")
    chain_length = _chain_element_count(raw_chain)
    trusted_proxies = _networks("ADMIN_TRUSTED_PROXY_NETWORKS")

    if remote_address is None:
        _diagnose_client_ip(request, "unknown", "invalid_remote_addr", chain_length)
        return "unknown"

    if not _address_in_networks(remote_address, trusted_proxies):
        ip_value = str(remote_address)
        _diagnose_client_ip(
            request,
            ip_value,
            "remote_addr_untrusted_proxy",
            chain_length,
        )
        return ip_value

    chain = _parse_forwarded_chain(raw_chain)
    if chain is None:
        _diagnose_client_ip(
            request,
            "unknown",
            "invalid_forwarded_chain",
            chain_length,
        )
        return "unknown"

    # Render guarantees that it sets the real client IP as the first element.
    # Later elements are validated for syntax and length, but they do not
    # participate in authorization and are not required to be Render proxies.
    ip_value = str(chain[0])
    _diagnose_client_ip(request, ip_value, "trusted_forwarded_header", len(chain))
    return ip_value


def _allowed_networks():
    return _networks("ADMIN_ALLOWED_NETWORKS")


def _ip_is_allowed(ip_value):
    networks = _allowed_networks()
    if not networks:
        return not settings.IS_PRODUCTION

    try:
        address = ipaddress.ip_address(ip_value)
    except ValueError:
        return False
    return _address_in_networks(address, networks)


def _ip_restriction_is_enabled():
    if getattr(settings, "ADMIN_IP_RESTRICTION_ENABLED", True):
        return True

    disabled_until = getattr(
        settings,
        "ADMIN_IP_RESTRICTION_DISABLED_UNTIL",
        None,
    )
    if disabled_until is None:
        # Production startup rejects this configuration. Outside production,
        # keep the flag's documented behavior without weakening production.
        return getattr(settings, "IS_PRODUCTION", False)

    return timezone.now() >= disabled_until


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalize_username(value):
    return unicodedata.normalize("NFKC", str(value or "")).strip().casefold()


def _scope_identifiers(ip_value, username):
    identifiers = []
    valid_ip = _parse_ip(ip_value)
    if valid_ip is not None:
        normalized_ip = str(valid_ip)
        identifiers.append(("ip", _digest(f"ip:{normalized_ip}")))
        if username:
            identifiers.append(
                ("pair", _digest(f"pair:{normalized_ip}\0{username}"))
            )
    if username:
        identifiers.append(("account", _digest(f"account:{username}")))
    return identifiers


def _identifiers(request):
    ip_value = _client_ip(request)
    username = _normalize_username(request.POST.get("username", ""))
    return ip_value, _scope_identifiers(ip_value, username)


def _cache_key(kind, identifier, suffix):
    return f"{_CACHE_NAMESPACE}:{kind}:{identifier}:{suffix}"


def _bucket_policy(kind):
    prefix = f"ADMIN_LOGIN_{kind.upper()}"
    return {
        "max_failures": getattr(settings, f"{prefix}_MAX_FAILURES"),
        "window_seconds": getattr(settings, f"{prefix}_WINDOW_SECONDS"),
        "lock_seconds": getattr(settings, f"{prefix}_LOCK_SECONDS"),
    }


def _active_lock(identifiers):
    now = time.time()
    locked_until = 0
    for kind, identifier in identifiers:
        value = cache.get(_cache_key(kind, identifier, "locked-until"), 0)
        try:
            locked_until = max(locked_until, float(value))
        except (TypeError, ValueError):
            continue
    return locked_until if locked_until > now else 0


def _register_failure(identifiers):
    now = time.time()
    locked_until = 0

    for kind, identifier in identifiers:
        policy = _bucket_policy(kind)
        failures_key = _cache_key(kind, identifier, "failures")
        if cache.add(
            failures_key,
            1,
            timeout=policy["window_seconds"],
        ):
            failures = 1
        else:
            try:
                failures = cache.incr(failures_key)
            except ValueError:
                cache.set(
                    failures_key,
                    1,
                    timeout=policy["window_seconds"],
                )
                failures = 1

        if failures < policy["max_failures"]:
            continue

        lock_key = _cache_key(kind, identifier, "locked-until")
        bucket_locked_until = now + policy["lock_seconds"]
        if not cache.add(
            lock_key,
            bucket_locked_until,
            timeout=policy["lock_seconds"],
        ):
            try:
                bucket_locked_until = float(cache.get(lock_key, 0))
            except (TypeError, ValueError):
                bucket_locked_until = 0
        cache.delete(failures_key)
        locked_until = max(locked_until, bucket_locked_until)

    return locked_until


def _clear_account_failures(identifiers):
    for kind, identifier in identifiers:
        if kind == "ip":
            continue
        cache.delete_many(
            [
                _cache_key(kind, identifier, "failures"),
                _cache_key(kind, identifier, "locked-until"),
            ]
        )


def _lockout_response(locked_until):
    retry_after = max(1, math.ceil(locked_until - time.time()))
    response = HttpResponse(
        "Demasiados intentos de acceso. Intente nuevamente mas tarde.",
        status=429,
        content_type="text/plain; charset=utf-8",
    )
    response["Retry-After"] = str(retry_after)
    response["Cache-Control"] = "no-store"
    return response


class AdminSecurityMiddleware:
    """Restrict Django Admin and throttle its password login."""

    def __init__(self, get_response):
        self.get_response = get_response
        self._last_restriction_state = None
        self._log_restriction_state(_ip_restriction_is_enabled())

    def _log_restriction_state(self, restriction_enabled):
        if restriction_enabled == self._last_restriction_state:
            return

        self._last_restriction_state = restriction_enabled
        configured_enabled = getattr(
            settings,
            "ADMIN_IP_RESTRICTION_ENABLED",
            True,
        )
        if not restriction_enabled:
            disabled_until = getattr(
                settings,
                "ADMIN_IP_RESTRICTION_DISABLED_UNTIL",
                None,
            )
            logger.warning(
                "SECURITY WARNING: Django Admin IP restriction is temporarily "
                "disabled until=%s production=%s; authentication, CSRF and "
                "login lockouts remain enabled",
                disabled_until.isoformat() if disabled_until else "missing",
                getattr(settings, "IS_PRODUCTION", False),
            )
        elif not configured_enabled:
            logger.warning(
                "Django Admin IP restriction has been automatically re-enabled "
                "because the temporary exception expired"
            )

    def __call__(self, request):
        prefix = _admin_prefix()
        if not request.path.startswith(prefix):
            return self.get_response(request)

        ip_value = _client_ip(request)
        restriction_enabled = _ip_restriction_is_enabled()
        self._log_restriction_state(restriction_enabled)
        if restriction_enabled and not _ip_is_allowed(ip_value):
            logger.warning(
                "admin_access_denied ip=%s path=%s",
                _mask_ip(ip_value),
                request.path,
            )
            return HttpResponseNotFound()

        login_path = f"{prefix}login/"
        if request.method != "POST" or request.path != login_path:
            return self.get_response(request)

        _, identifiers = _identifiers(request)
        locked_until = _active_lock(identifiers)
        if locked_until:
            logger.warning("admin_login_blocked ip=%s", _mask_ip(ip_value))
            return _lockout_response(locked_until)

        response = self.get_response(request)
        if getattr(request, "user", None) is not None and request.user.is_authenticated:
            _clear_account_failures(identifiers)
            logger.info(
                "admin_login_success user_id=%s ip=%s",
                request.user.pk,
                _mask_ip(ip_value),
            )
            return response

        locked_until = _register_failure(identifiers)
        logger.warning("admin_login_failed ip=%s", _mask_ip(ip_value))
        if locked_until:
            logger.error("admin_login_lockout ip=%s", _mask_ip(ip_value))
            return _lockout_response(locked_until)
        return response
