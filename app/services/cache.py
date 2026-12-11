import json
import logging

from fastapi.encoders import jsonable_encoder
from redis.exceptions import RedisError

from app.redis_client import redis_client
from app.config import settings


logger = logging.getLogger(__name__)


def get_cache(key: str):
    try:
        data = redis_client.get(key)

        if data is None:
            return None

        return json.loads(data)

    except (RedisError, ValueError):
        logger.warning("Cache read failed")
        return None


def set_cache(key: str, data):
    try:
        redis_client.set(
            key,
            json.dumps(jsonable_encoder(data)),
            ex=settings.cache_ttl_seconds
        )

    except RedisError:
        logger.warning("Cache write failed")


def delete_cache_pattern(pattern: str):
    try:
        for key in redis_client.scan_iter(
            match=pattern
        ):
            redis_client.delete(key)

    except RedisError:
        logger.warning("Cache invalidation failed")


def invalidate_project_cache(organization_id: int):
    delete_cache_pattern(
        f"flowops:org:{organization_id}:projects:*"
    )