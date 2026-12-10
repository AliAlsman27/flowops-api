from fastapi import HTTPException
from redis.exceptions import RedisError

from app.redis_client import redis_client


RATE_LIMIT_SCRIPT = """
local count = redis.call("INCR", KEYS[1])

if count == 1 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
end

local ttl = redis.call("TTL", KEYS[1])

return {count, ttl}
"""


def check_rate_limit(
    key: str,
    limit: int,
    window: int
):
    try:
        count, ttl = redis_client.eval(
            RATE_LIMIT_SCRIPT,
            1,
            key,
            window
        )

    except RedisError:
        raise HTTPException(
            status_code=503,
            detail="Authentication temporarily unavailable"
        )

    if count > limit:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Try again later.",
            headers={
                "Retry-After": str(max(ttl, 1))
            }
        )