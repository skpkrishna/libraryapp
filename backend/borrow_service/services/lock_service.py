"""Distributed lock service using Valkey SET NX EX for concurrency control."""

import asyncio
import time
from uuid import uuid4

from redis.asyncio import Redis

from borrow_service.config import get_settings


class DistributedLockService:
    """Valkey-based distributed lock using SET NX EX and Lua compare-and-delete.

    Used to prevent race conditions during concurrent borrow operations
    on the same book. Lock key format: lock:book:{book_id}, expiry: 10s.
    """

    # Lua script for atomic compare-and-delete (release only if we own the lock)
    RELEASE_SCRIPT = """
    if redis.call("get", KEYS[1]) == ARGV[1] then
        return redis.call("del", KEYS[1])
    else
        return 0
    end
    """

    def __init__(self, redis: Redis) -> None:
        self.redis = redis
        settings = get_settings()
        self.default_timeout = settings.lock_timeout_seconds
        self.expiry_seconds = settings.lock_expiry_seconds

    async def acquire(self, resource: str, timeout: float | None = None) -> str | None:
        """Acquire a distributed lock on the given resource.

        Spin-waits with Valkey SET NX EX until the lock is acquired or the
        timeout is reached.

        Args:
            resource: The resource identifier (e.g. "book:{book_id}").
            timeout: Maximum seconds to wait for lock acquisition.
                     Defaults to config lock_timeout_seconds (5.0).

        Returns:
            A unique lock_id string on success, or None if the timeout expired.
        """
        if timeout is None:
            timeout = self.default_timeout

        lock_id = str(uuid4())
        key = f"lock:{resource}"
        deadline = time.monotonic() + timeout

        while time.monotonic() < deadline:
            if await self.redis.set(key, lock_id, nx=True, ex=self.expiry_seconds):
                return lock_id
            await asyncio.sleep(0.05)

        return None

    async def release(self, resource: str, lock_id: str) -> bool:
        """Release the distributed lock only if we still own it.

        Uses a Lua script for atomic compare-and-delete to ensure safety
        even if the lock has been acquired by another process.

        Args:
            resource: The resource identifier used during acquire.
            lock_id: The lock_id returned by acquire.

        Returns:
            True if the lock was successfully released, False otherwise.
        """
        key = f"lock:{resource}"
        result = await self.redis.eval(self.RELEASE_SCRIPT, 1, key, lock_id)
        return result == 1
