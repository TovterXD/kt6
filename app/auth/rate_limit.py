from hashlib import sha256

from fastapi import HTTPException, Request
from redis import Redis
from redis.exceptions import RedisError

from app.config import settings

redis_client = Redis.from_url(f"{settings.redis_url.rstrip('/')}/1", socket_connect_timeout=1, socket_timeout=1)
increment = redis_client.register_script("""
local attempts = redis.call('INCR', KEYS[1])
if attempts == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return {attempts, redis.call('TTL', KEYS[1])}
""")


def enforce_login_limit(request: Request, email: str) -> None:
    ip = request.client.host if request.client else "unknown"
    ip_key = sha256(ip.encode()).hexdigest()
    identity_key = sha256(f"{ip}\n{email}".encode()).hexdigest()
    for key, limit in (
        (f"helpdesk:login:ip:{ip_key}", settings.login_ip_limit),
        (f"helpdesk:login:identity:{identity_key}", settings.login_identity_limit),
    ):
        try:
            attempts, ttl = increment(keys=[key], args=[settings.login_window_seconds])
        except RedisError as exc:
            raise HTTPException(503, "Вход временно недоступен. Попробуйте позже.") from exc
        if attempts > limit:
            raise HTTPException(429, "Слишком много попыток входа. Попробуйте позже.", headers={"Retry-After": str(max(1, ttl))})
