"""Limits on repeated attempts, kept in memory.

Correct for one backend process, which is how Growwise runs. More processes
would each keep their own count, so this would then need shared storage.
"""

import ipaddress
from collections import deque
from collections.abc import Callable
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, status

from app.core.config import app_settings, parse_trusted_proxies

MAX_TRACKED_KEYS = 10_000


class AttemptLimiter:
    """Allow `limit` attempts per key within a sliding time window."""

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._attempts: dict[str, deque[float]] = {}
        self._lock = Lock()

    def hit(self, key: str) -> None:
        """Count an attempt, or refuse it with 429 when there were too many.

        Checking and counting happen together, so parallel requests cannot all
        pass the check first.
        """
        with self._lock:
            now = self._clock()
            if len(self._attempts) >= MAX_TRACKED_KEYS:
                self._forget_expired(now)
            attempts = self._attempts.setdefault(key, deque())
            while attempts and attempts[0] <= now - self._window:
                attempts.popleft()
            if len(attempts) >= self._limit:
                retry_after = ceil(attempts[0] + self._window - now)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many attempts. Please wait and try again.",
                    headers={"Retry-After": str(retry_after)},
                )
            attempts.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._attempts.clear()

    def _forget_expired(self, now: float) -> None:
        self._attempts = {
            key: attempts
            for key, attempts in self._attempts.items()
            if attempts and attempts[-1] > now - self._window
        }


FIFTEEN_MINUTES = 15 * 60

# Failed logins for one account from one address. Counting per address as well
# means a stranger cannot lock a student out of their own account.
login_failures = AttemptLimiter(limit=10, window_seconds=FIFTEEN_MINUTES)
# Behind an opaque reverse proxy without TRUSTED_PROXY_IPS (such as Render),
# connections from one user can rotate across multiple proxy peer IPs. Enforce a
# per-account cap on unrecognized clients when proxy IPs are not configured so
# proxy rotation cannot bypass brute-force throttling, while recognized
# browsers (holding a signed known-client cookie for that account) use a
# separate device-scoped limiter so strangers cannot lock them out.
account_login_failures = AttemptLimiter(limit=10, window_seconds=FIFTEEN_MINUTES)
known_client_login_failures = AttemptLimiter(limit=10, window_seconds=FIFTEEN_MINUTES)
# All logins and registrations from one address. These are generous, because a
# whole college can share one address.
login_attempts = AttemptLimiter(limit=200, window_seconds=FIFTEEN_MINUTES)
registrations = AttemptLimiter(limit=60, window_seconds=60 * 60)
# Requirement searches by one student. Each can keep the local model busy.
suggestion_runs = AttemptLimiter(limit=10, window_seconds=60 * 60)
# Agent work by one student: whole runs, and single questions or answers.
agent_runs = AttemptLimiter(limit=10, window_seconds=60 * 60)
agent_steps = AttemptLimiter(limit=60, window_seconds=60 * 60)


def _parse_ip(
    value: str | None,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if not value:
        return None
    token = value.strip()
    if not token or any(ch.isspace() for ch in token):
        return None
    try:
        parsed = ipaddress.ip_address(token)
    except ValueError:
        return None
    if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped is not None:
        return parsed.ipv4_mapped
    return parsed


def _is_trusted_proxy(
    address: ipaddress.IPv4Address | ipaddress.IPv6Address,
    trusted_networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...],
) -> bool:
    return any(address in network for network in trusted_networks)


def _extract_from_forwarded_for(
    header_values: list[str],
    trusted_networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...],
) -> str | None:
    """Walk X-Forwarded-For right-to-left and stop at the first untrusted IP.

    Fails closed (returns None) if any rightmost entry before an untrusted IP
    is malformed, so client-supplied leftmost entries are never trusted.
    """
    hops = [part.strip() for line in header_values for part in line.split(",")]
    if not hops:
        return None
    for raw_hop in reversed(hops):
        ip = _parse_ip(raw_hop)
        if ip is None:
            return None
        if not _is_trusted_proxy(ip, trusted_networks):
            return str(ip)
    return None


def client_address(request: Request) -> str:
    """Return the caller's address safely without trusting spoofed headers.

    Forwarded headers are only consulted when `request.client.host` (the real
    TCP peer, preserved because Uvicorn runs without wildcard `--proxy-headers`)
    belongs to `TRUSTED_PROXY_IPS`. Never trusts the leftmost `X-Forwarded-For`
    entry and fails safely back to the verified socket peer when headers are
    missing, malformed, or spoofed directly.
    """
    peer_raw = request.client.host if request.client else None
    if not peer_raw:
        return "unknown"

    peer_ip = _parse_ip(peer_raw)
    if peer_ip is None:
        return peer_raw

    trusted_raw = app_settings.TRUSTED_PROXY_IPS.strip()
    if not trusted_raw:
        return str(peer_ip)

    try:
        trusted_networks = parse_trusted_proxies(trusted_raw)
    except ValueError:
        return str(peer_ip)

    if not trusted_networks or not _is_trusted_proxy(peer_ip, trusted_networks):
        return str(peer_ip)

    header_name = app_settings.CLIENT_IP_HEADER.strip()
    if header_name:
        platform_values = request.headers.getlist(header_name)
        if len(platform_values) == 1:
            platform_ip = _parse_ip(platform_values[0])
            if platform_ip is not None and not _is_trusted_proxy(
                platform_ip, trusted_networks
            ):
                return str(platform_ip)

    forwarded = _extract_from_forwarded_for(
        request.headers.getlist("x-forwarded-for"),
        trusted_networks,
    )
    return forwarded or str(peer_ip)
