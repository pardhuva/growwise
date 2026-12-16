"""Limits on repeated attempts, kept in memory.

Correct for one backend process, which is how Growwise runs. More processes
would each keep their own count, so this would then need shared storage.
"""

from collections import deque
from collections.abc import Callable
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, status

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
# All logins and registrations from one address. These are generous, because a
# whole college can share one address.
login_attempts = AttemptLimiter(limit=200, window_seconds=FIFTEEN_MINUTES)
registrations = AttemptLimiter(limit=60, window_seconds=60 * 60)
# Requirement searches by one student. Each can keep the local model busy.
suggestion_runs = AttemptLimiter(limit=10, window_seconds=60 * 60)
# Agent work by one student: whole runs, and single questions or answers.
agent_runs = AttemptLimiter(limit=10, window_seconds=60 * 60)
agent_steps = AttemptLimiter(limit=60, window_seconds=60 * 60)


def client_address(request: Request) -> str:
    """Return the caller's address.

    Behind a proxy this is the proxy's address unless uvicorn is told to trust
    it, with the FORWARDED_ALLOW_IPS setting.
    """
    return request.client.host if request.client else "unknown"
