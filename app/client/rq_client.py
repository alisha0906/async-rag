from functools import lru_cache

from redis import Redis
from rq import Queue

from ..config import get_settings


@lru_cache
def get_queue() -> Queue:
    s = get_settings()
    return Queue(connection=Redis(host=s.redis_host, port=s.redis_port))
