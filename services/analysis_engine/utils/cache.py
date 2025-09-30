"""
Cache Manager Utility for Analysis Engine
Handles Redis-based caching for analysis results and contract data
"""

import json
import pickle
import hashlib
import time
from typing import Any, Optional, List, Dict, Set, Union
from datetime import datetime, timedelta
from contextlib import contextmanager
import logging
from functools import wraps
from dataclasses import dataclass, asdict
from enum import Enum

import redis
from redis.exceptions import RedisError, ConnectionError, TimeoutError
from redis.sentinel import Sentinel

logger = logging.getLogger(__name__)


class CacheKeyPrefix(Enum):
    """Cache key prefixes for different data types"""
    ANALYSIS = "analysis"
    FINDINGS = "findings"
    CONTRACT = "contract"
    BYTECODE = "bytecode"
    METADATA = "metadata"
    LOCK = "lock"
    RATE_LIMIT = "ratelimit"
    STATS = "stats"


@dataclass
class CacheEntry:
    """Represents a cache entry with metadata"""
    key: str
    value: Any
    created_at: float
    ttl: Optional[int]
    hits: int = 0

    def is_expired(self) -> bool:
        """Check if entry is expired"""
        if self.ttl is None:
            return False
        return time.time() > (self.created_at + self.ttl)


class CacheManager:
    """
    Redis-based cache manager for analysis results and contract data
    Supports various data types and provides TTL management
    """

    def __init__(self, redis_url: str, **kwargs):
        """
        Initialize cache manager with Redis connection

        Args:
            redis_url: Redis connection URL
            **kwargs: Additional Redis connection parameters
        """
        self.redis_url = redis_url
        self.connection_pool = None
        self.client: Optional[redis.Redis] = None
        self.pipeline_mode = False

        # Configuration
        self.max_retries = kwargs.get('max_retries', 3)
        self.retry_delay = kwargs.get('retry_delay', 1.0)
        self.socket_timeout = kwargs.get('socket_timeout', 5.0)
        self.connection_pool_size = kwargs.get('pool_size', 50)

        # Statistics
        self.hits = 0
        self.misses = 0
        self.errors = 0

        # Connect to Redis
        self._connect()

    def _connect(self):
        """Establish connection to Redis"""
        try:
            # Parse connection URL
            if self.redis_url.startswith('redis-sentinel://'):
                # Sentinel configuration
                self._connect_sentinel()
            else:
                # Standard Redis connection
                self.connection_pool = redis.ConnectionPool.from_url(
                    self.redis_url,
                    max_connections=self.connection_pool_size,
                    socket_timeout=self.socket_timeout,
                    socket_connect_timeout=self.socket_timeout,
                    decode_responses=True
                )
                self.client = redis.Redis(connection_pool=self.connection_pool)

            # Test connection
            self.client.ping()
            logger.info("Connected to Redis cache")

        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            # Create null cache client for fallback
            self.client = NullCache()

    def _connect_sentinel(self):
        """Connect via Redis Sentinel for HA"""
        # Parse sentinel URL format: redis-sentinel://host1:port1,host2:port2/service_name
        # This would need proper implementation for production
        raise NotImplementedError("Sentinel support not implemented")

    def ping(self) -> bool:
        """Test Redis connection"""
        try:
            if self.client:
                return self.client.ping()
            return False
        except Exception as e:
            logger.error(f"Redis ping failed: {e}")
            self.errors += 1
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get value from cache

        Args:
            key: Cache key
            default: Default value if key not found

        Returns:
            Cached value or default
        """
        try:
            value = self.client.get(key)
            if value is not None:
                self.hits += 1
                # Try to deserialize JSON first
                try:
                    return json.loads(value)
                except (json.JSONDecodeError, TypeError):
                    # Return as string if not JSON
                    return value
            else:
                self.misses += 1
                return default

        except Exception as e:
            logger.error(f"Cache get error for key {key}: {e}")
            self.errors += 1
            return default

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        Set value in cache

        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds

        Returns:
            Success status
        """
        try:
            # Serialize value
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            elif not isinstance(value, (str, bytes, int, float)):
                value = str(value)

            if ttl:
                return self.client.setex(key, ttl, value)
            else:
                return self.client.set(key, value)

        except Exception as e:
            logger.error(f"Cache set error for key {key}: {e}")
            self.errors += 1
            return False

    def delete(self, key: str) -> bool:
        """Delete key from cache"""
        try:
            return bool(self.client.delete(key))
        except Exception as e:
            logger.error(f"Cache delete error for key {key}: {e}")
            self.errors += 1
            return False

    def exists(self, key: str) -> bool:
        """Check if key exists in cache"""
        try:
            return bool(self.client.exists(key))
        except Exception as e:
            logger.error(f"Cache exists error for key {key}: {e}")
            self.errors += 1
            return False

    def expire(self, key: str, ttl: int) -> bool:
        """Set expiration time for key"""
        try:
            return bool(self.client.expire(key, ttl))
        except Exception as e:
            logger.error(f"Cache expire error for key {key}: {e}")
            self.errors += 1
            return False

    def get_ttl(self, key: str) -> int:
        """Get remaining TTL for key"""
        try:
            ttl = self.client.ttl(key)
            return ttl if ttl >= 0 else -1
        except Exception as e:
            logger.error(f"Cache TTL error for key {key}: {e}")
            self.errors += 1
            return -1

    def incr(self, key: str, amount: int = 1) -> Optional[int]:
        """Increment counter"""
        try:
            return self.client.incr(key, amount)
        except Exception as e:
            logger.error(f"Cache incr error for key {key}: {e}")
            self.errors += 1
            return None

    def decr(self, key: str, amount: int = 1) -> Optional[int]:
        """Decrement counter"""
        try:
            return self.client.decr(key, amount)
        except Exception as e:
            logger.error(f"Cache decr error for key {key}: {e}")
            self.errors += 1
            return None

    # Hash operations
    def hset(self, name: str, key: str, value: Any) -> bool:
        """Set hash field"""
        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            return bool(self.client.hset(name, key, value))
        except Exception as e:
            logger.error(f"Cache hset error: {e}")
            self.errors += 1
            return False

    def hget(self, name: str, key: str, default: Any = None) -> Any:
        """Get hash field"""
        try:
            value = self.client.hget(name, key)
            if value is not None:
                try:
                    return json.loads(value)
                except (json.JSONDecodeError, TypeError):
                    return value
            return default
        except Exception as e:
            logger.error(f"Cache hget error: {e}")
            self.errors += 1
            return default

    def hgetall(self, name: str) -> Dict[str, Any]:
        """Get all hash fields"""
        try:
            data = self.client.hgetall(name)
            result = {}
            for key, value in data.items():
                try:
                    result[key] = json.loads(value)
                except (json.JSONDecodeError, TypeError):
                    result[key] = value
            return result
        except Exception as e:
            logger.error(f"Cache hgetall error: {e}")
            self.errors += 1
            return {}

    def hdel(self, name: str, *keys) -> int:
        """Delete hash fields"""
        try:
            return self.client.hdel(name, *keys)
        except Exception as e:
            logger.error(f"Cache hdel error: {e}")
            self.errors += 1
            return 0

    # Set operations
    def sadd(self, name: str, *values) -> int:
        """Add members to set"""
        try:
            return self.client.sadd(name, *values)
        except Exception as e:
            logger.error(f"Cache sadd error: {e}")
            self.errors += 1
            return 0

    def srem(self, name: str, *values) -> int:
        """Remove members from set"""
        try:
            return self.client.srem(name, *values)
        except Exception as e:
            logger.error(f"Cache srem error: {e}")
            self.errors += 1
            return 0

    def smembers(self, name: str) -> Set[str]:
        """Get all set members"""
        try:
            return self.client.smembers(name)
        except Exception as e:
            logger.error(f"Cache smembers error: {e}")
            self.errors += 1
            return set()

    def sismember(self, name: str, value: str) -> bool:
        """Check if value is in set"""
        try:
            return bool(self.client.sismember(name, value))
        except Exception as e:
            logger.error(f"Cache sismember error: {e}")
            self.errors += 1
            return False

    # List operations
    def lpush(self, name: str, *values) -> int:
        """Push values to list head"""
        try:
            serialized = []
            for value in values:
                if isinstance(value, (dict, list)):
                    serialized.append(json.dumps(value))
                else:
                    serialized.append(value)
            return self.client.lpush(name, *serialized)
        except Exception as e:
            logger.error(f"Cache lpush error: {e}")
            self.errors += 1
            return 0

    def rpush(self, name: str, *values) -> int:
        """Push values to list tail"""
        try:
            serialized = []
            for value in values:
                if isinstance(value, (dict, list)):
                    serialized.append(json.dumps(value))
                else:
                    serialized.append(value)
            return self.client.rpush(name, *serialized)
        except Exception as e:
            logger.error(f"Cache rpush error: {e}")
            self.errors += 1
            return 0

    def lrange(self, name: str, start: int, end: int) -> List[Any]:
        """Get list range"""
        try:
            values = self.client.lrange(name, start, end)
            result = []
            for value in values:
                try:
                    result.append(json.loads(value))
                except (json.JSONDecodeError, TypeError):
                    result.append(value)
            return result
        except Exception as e:
            logger.error(f"Cache lrange error: {e}")
            self.errors += 1
            return []

    def llen(self, name: str) -> int:
        """Get list length"""
        try:
            return self.client.llen(name)
        except Exception as e:
            logger.error(f"Cache llen error: {e}")
            self.errors += 1
            return 0

    # Atomic operations
    @contextmanager
    def lock(self, name: str, timeout: int = 10, blocking: bool = True):
        """
        Distributed lock context manager

        Args:
            name: Lock name
            timeout: Lock timeout in seconds
            blocking: Whether to block waiting for lock
        """
        lock_key = f"{CacheKeyPrefix.LOCK.value}:{name}"
        lock_value = str(time.time())
        acquired = False

        try:
            # Try to acquire lock
            if blocking:
                while not acquired:
                    acquired = self.client.set(lock_key, lock_value, nx=True, ex=timeout)
                    if not acquired:
                        time.sleep(0.1)
            else:
                acquired = self.client.set(lock_key, lock_value, nx=True, ex=timeout)

            if acquired:
                yield
            else:
                raise TimeoutError(f"Failed to acquire lock: {name}")

        finally:
            if acquired:
                # Release lock only if we own it
                current_value = self.client.get(lock_key)
                if current_value == lock_value:
                    self.client.delete(lock_key)

    @contextmanager
    def pipeline(self):
        """Pipeline context manager for batch operations"""
        pipe = self.client.pipeline()
        try:
            yield pipe
            pipe.execute()
        except Exception as e:
            logger.error(f"Pipeline execution error: {e}")
            self.errors += 1
            raise

    # Rate limiting
    def check_rate_limit(self, key: str, limit: int, window: int) -> bool:
        """
        Check rate limit using sliding window

        Args:
            key: Rate limit key
            limit: Maximum requests
            window: Time window in seconds

        Returns:
            True if under limit, False if exceeded
        """
        try:
            now = time.time()
            rate_key = f"{CacheKeyPrefix.RATE_LIMIT.value}:{key}"

            with self.pipeline() as pipe:
                # Remove old entries
                pipe.zremrangebyscore(rate_key, 0, now - window)
                # Add current request
                pipe.zadd(rate_key, {str(now): now})
                # Count requests in window
                pipe.zcard(rate_key)
                # Set expiry
                pipe.expire(rate_key, window + 1)

                results = pipe.execute()
                count = results[2]

                return count <= limit

        except Exception as e:
            logger.error(f"Rate limit check error: {e}")
            self.errors += 1
            return True  # Fail open

    # Cache patterns
    def get_or_set(self, key: str, func: callable, ttl: Optional[int] = None) -> Any:
        """
        Get from cache or compute and set

        Args:
            key: Cache key
            func: Function to compute value if not cached
            ttl: Time to live

        Returns:
            Cached or computed value
        """
        value = self.get(key)
        if value is None:
            value = func()
            self.set(key, value, ttl)
        return value

    def invalidate_pattern(self, pattern: str) -> int:
        """
        Invalidate all keys matching pattern

        Args:
            pattern: Key pattern (e.g., "analysis:*")

        Returns:
            Number of keys deleted
        """
        try:
            keys = self.client.keys(pattern)
            if keys:
                return self.client.delete(*keys)
            return 0
        except Exception as e:
            logger.error(f"Pattern invalidation error: {e}")
            self.errors += 1
            return 0

    def get_statistics(self) -> Dict[str, Any]:
        """Get cache statistics"""
        try:
            info = self.client.info('stats')
            return {
                'hits': self.hits,
                'misses': self.misses,
                'errors': self.errors,
                'hit_rate': self.hits / (self.hits + self.misses) if (self.hits + self.misses) > 0 else 0,
                'redis_stats': {
                    'total_connections_received': info.get('total_connections_received', 0),
                    'total_commands_processed': info.get('total_commands_processed', 0),
                    'instantaneous_ops_per_sec': info.get('instantaneous_ops_per_sec', 0),
                    'keyspace_hits': info.get('keyspace_hits', 0),
                    'keyspace_misses': info.get('keyspace_misses', 0),
                }
            }
        except Exception as e:
            logger.error(f"Failed to get statistics: {e}")
            return {
                'hits': self.hits,
                'misses': self.misses,
                'errors': self.errors,
                'hit_rate': self.hits / (self.hits + self.misses) if (self.hits + self.misses) > 0 else 0
            }

    def flush_all(self) -> bool:
        """Flush all cache data (use with caution)"""
        try:
            return self.client.flushall()
        except Exception as e:
            logger.error(f"Flush all error: {e}")
            self.errors += 1
            return False

    def close(self):
        """Close Redis connection"""
        try:
            if self.client:
                self.client.close()
            if self.connection_pool:
                self.connection_pool.disconnect()
            logger.info("Cache connection closed")
        except Exception as e:
            logger.error(f"Error closing cache connection: {e}")


class NullCache:
    """
    Null cache implementation for fallback when Redis is unavailable
    All operations are no-ops returning appropriate defaults
    """

    def ping(self) -> bool:
        return False

    def get(self, key: str, default: Any = None) -> Any:
        return default

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        return False

    def delete(self, key: str) -> bool:
        return False

    def exists(self, key: str) -> bool:
        return False

    def expire(self, key: str, ttl: int) -> bool:
        return False

    def ttl(self, key: str) -> int:
        return -1

    def incr(self, key: str, amount: int = 1) -> Optional[int]:
        return None

    def decr(self, key: str, amount: int = 1) -> Optional[int]:
        return None

    def hset(self, name: str, key: str, value: Any) -> bool:
        return False

    def hget(self, name: str, key: str, default: Any = None) -> Any:
        return default

    def hgetall(self, name: str) -> Dict[str, Any]:
        return {}

    def hdel(self, name: str, *keys) -> int:
        return 0

    def sadd(self, name: str, *values) -> int:
        return 0

    def srem(self, name: str, *values) -> int:
        return 0

    def smembers(self, name: str) -> Set[str]:
        return set()

    def sismember(self, name: str, value: str) -> bool:
        return False

    def keys(self, pattern: str) -> List[str]:
        return []

    def pipeline(self):
        return self

    def execute(self):
        return []

    def close(self):
        pass

    def flushall(self) -> bool:
        return False

    def info(self, section: str = None) -> dict:
        return {}


def cached(ttl: int = 300, key_prefix: str = ""):
    """
    Decorator for caching function results

    Args:
        ttl: Time to live in seconds
        key_prefix: Optional key prefix
    """
    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Generate cache key from function name and arguments
            cache_key = f"{key_prefix}:{func.__name__}:{str(args)}:{str(kwargs)}"
            cache_key = hashlib.md5(cache_key.encode()).hexdigest()

            # Try to get from cache
            if hasattr(self, 'cache_manager'):
                result = self.cache_manager.get(cache_key)
                if result is not None:
                    return result

            # Compute result
            result = func(self, *args, **kwargs)

            # Store in cache
            if hasattr(self, 'cache_manager') and result is not None:
                self.cache_manager.set(cache_key, result, ttl)

            return result
        return wrapper
    return decorator
