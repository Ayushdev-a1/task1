import hmac
import threading
import time
from collections import defaultdict, deque
from typing import Deque

from fastapi import Header, HTTPException, Request, WebSocket, status

from config import APP_API_KEY


def get_client_ip_from_request(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def get_client_ip_from_ws(ws: WebSocket) -> str:
    forwarded_for = ws.headers.get("x-forwarded-for", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if ws.client and ws.client.host:
        return ws.client.host
    return "unknown"


def _assert_api_key_configured() -> None:
    if not APP_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Server misconfigured: APP_API_KEY is not set",
        )


def _is_valid_api_key(candidate: str | None) -> bool:
    if not candidate or not APP_API_KEY:
        return False
    return hmac.compare_digest(candidate, APP_API_KEY)


async def require_http_api_key(x_api_key: str | None = Header(default=None)) -> str:
    _assert_api_key_configured()
    if not _is_valid_api_key(x_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
        )
    return x_api_key  # type: ignore[return-value]


def validate_ws_api_key(ws: WebSocket) -> bool:
    if not APP_API_KEY:
        return False
    header_key = ws.headers.get("x-api-key")
    query_key = ws.query_params.get("api_key")
    return _is_valid_api_key(header_key) or _is_valid_api_key(query_key)


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._events: dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(now)
            return True


class ConnectionLimiter:
    def __init__(self, max_connections_per_key: int):
        self.max_connections_per_key = max_connections_per_key
        self._counts = defaultdict(int)
        self._lock = threading.Lock()

    def try_acquire(self, key: str) -> bool:
        with self._lock:
            if self._counts[key] >= self.max_connections_per_key:
                return False
            self._counts[key] += 1
            return True

    def release(self, key: str) -> None:
        with self._lock:
            if self._counts[key] > 0:
                self._counts[key] -= 1
            if self._counts[key] == 0:
                del self._counts[key]
