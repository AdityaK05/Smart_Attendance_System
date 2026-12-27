"""
Rate limiter supporting:
- IP + account-scoped keys
- Trusted proxy header parsing (X-Forwarded-For / X-Real-IP)
- Optional Redis backend (REDIS_URL) with clean in-memory fallback for single-node/dev/tests
"""
import ipaddress
import logging
import time
from typing import Optional

from fastapi import HTTPException, Request, status

from app.core.config import settings

logger = logging.getLogger(__name__)

_all_limiters: list["RateLimiter"] = []
_redis_client = None
_redis_initialized = False


def _get_redis():
    global _redis_client, _redis_initialized
    if _redis_initialized:
        return _redis_client
    _redis_initialized = True
    if not settings.REDIS_URL:
        return None
    try:
        import redis

        client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=2, decode_responses=True)
        client.ping()
        _redis_client = client
        logger.info("Rate limiter connected to Redis backend.")
    except Exception as exc:
        logger.warning(f"Redis unavailable for rate limiting, falling back to in-memory: {exc}")
        _redis_client = None
    return _redis_client


def _is_trusted_proxy(remote_ip: str) -> bool:
    trusted = settings.trusted_proxies_list
    if not trusted:
        return False
    try:
        addr = ipaddress.ip_address(remote_ip)
    except ValueError:
        return False
    for entry in trusted:
        try:
            if "/" in entry:
                if addr in ipaddress.ip_network(entry, strict=False):
                    return True
            elif addr == ipaddress.ip_address(entry):
                return True
        except ValueError:
            continue
    return False


def get_client_ip(request: Request) -> str:
    """
    Returns client IP, honoring X-Forwarded-For / X-Real-IP only when the direct
    peer IP is listed in TRUSTED_PROXIES.
    """
    direct_ip = request.client.host if request.client else "unknown"
    if _is_trusted_proxy(direct_ip):
        xff = request.headers.get("x-forwarded-for")
        if xff:
            # First untrusted hop from the right or leftmost client IP
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            for candidate in reversed(parts):
                if not _is_trusted_proxy(candidate):
                    return candidate
            if parts:
                return parts[0]
        xri = request.headers.get("x-real-ip")
        if xri and xri.strip():
            return xri.strip()
    return direct_ip


class RateLimiter:
    def __init__(self, max_requests: int = 5, window_seconds: int = 60, namespace: str = "default"):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.namespace = namespace
        self.requests: dict[str, list[float]] = {}
        _all_limiters.append(self)

    def _hit_memory(self, key: str) -> bool:
        now = time.monotonic()
        bucket = self.requests.get(key, [])
        bucket = [t for t in bucket if now - t < self.window_seconds]
        if len(bucket) >= self.max_requests:
            self.requests[key] = bucket
            return False
        bucket.append(now)
        self.requests[key] = bucket
        return True

    def _hit_redis(self, client, key: str) -> bool:
        redis_key = f"rl:{self.namespace}:{key}"
        pipe = client.pipeline()
        pipe.incr(redis_key, 1)
        pipe.expire(redis_key, self.window_seconds)
        count, _ = pipe.execute()
        return int(count) <= self.max_requests

    def check_key(self, key: str) -> None:
        client = _get_redis()
        if client is not None:
            try:
                allowed = self._hit_redis(client, key)
            except Exception as exc:
                logger.warning(f"Redis rate limit error, falling back to memory: {exc}")
                allowed = self._hit_memory(key)
        else:
            allowed = self._hit_memory(key)

        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(self.window_seconds)},
            )

    def __call__(self, request: Request, account_id: Optional[str] = None):
        ip = get_client_ip(request)
        self.check_key(f"ip:{ip}")
        if account_id:
            self.check_key(f"acct:{account_id.strip().lower()}")

    def reset(self):
        self.requests.clear()


def reset_all_limiters():
    for limiter in _all_limiters:
        limiter.reset()
