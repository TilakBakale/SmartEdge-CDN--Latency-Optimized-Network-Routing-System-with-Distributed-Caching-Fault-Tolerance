from __future__ import annotations

import asyncio
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


Policy = Literal["LRU", "LFU"]


@dataclass
class CacheEntry:
    path: Path
    size_bytes: int
    last_access_ns: int
    freq: int
    created_at_ns: int  # Time when file was cached (for TTL expiration)


class FileCache:
    """
    File-based cache with an in-memory index.
    - LRU: evict least recently accessed (oldest last_access_ns)
    - LFU: evict least frequently used, tie-breaker by oldest last_access_ns
    """

    def __init__(self, root: Path, max_bytes: int, policy: Policy, ttl_seconds: int = 30) -> None:
        self.root = root
        self.max_bytes = max_bytes
        self.policy: Policy = policy
        self.ttl_seconds = ttl_seconds  # Time-to-live in seconds (default 30s)
        self.ttl_ns = ttl_seconds * 1_000_000_000  # Convert to nanoseconds
        self._index: dict[str, CacheEntry] = {}
        self._total_bytes = 0
        self._lock = asyncio.Lock()
        self.root.mkdir(parents=True, exist_ok=True)

    @property
    def total_bytes(self) -> int:
        return self._total_bytes

    @property
    def item_count(self) -> int:
        return len(self._index)

    def keys(self) -> list[str]:
        return list(self._index.keys())

    def _key_to_path(self, key: str) -> Path:
        # Prevent path traversal
        key = key.replace("\\", "/")
        key = "/".join([p for p in key.split("/") if p not in ("", ".", "..")])
        return self.root / key

    def _now_ns(self) -> int:
        # Works across platforms/event loops (including Windows ProactorEventLoop).
        return time.monotonic_ns()

    async def has(self, key: str) -> bool:
        async with self._lock:
            return key in self._index and self._index[key].path.exists()

    async def get_path_and_touch(self, key: str) -> Path | None:
        async with self._lock:
            ent = self._index.get(key)
            if not ent:
                return None
            
            # Check if cache entry has expired
            now_ns = self._now_ns()
            
            # If created_at_ns doesn't exist (legacy entry from before TTL feature),
            # treat as expired to force refresh
            if not hasattr(ent, 'created_at_ns'):
                # Old entry without TTL tracking - expire it immediately
                self._total_bytes -= ent.size_bytes
                self._index.pop(key, None)
                try:
                    ent.path.unlink(missing_ok=True)
                    self._prune_empty_dirs(ent.path.parent)
                except OSError:
                    pass
                return None
            
            age_ns = now_ns - ent.created_at_ns
            if age_ns > self.ttl_ns:
                # Cache expired - remove it and return None to trigger fresh fetch
                self._total_bytes -= ent.size_bytes
                self._index.pop(key, None)
                try:
                    ent.path.unlink(missing_ok=True)
                    self._prune_empty_dirs(ent.path.parent)
                except OSError:
                    pass
                return None
            
            if not ent.path.exists():
                # stale index
                self._total_bytes -= ent.size_bytes
                self._index.pop(key, None)
                return None
            ent.last_access_ns = now_ns
            ent.freq += 1
            return ent.path

    async def put_bytes(self, key: str, data: bytes) -> tuple[Path, list[str]]:
        """
        Writes object to disk and evicts as needed.
        Returns (path, evicted_keys).
        """
        async with self._lock:
            p = self._key_to_path(key)
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_bytes(data)
            tmp.replace(p)

            size = len(data)
            now = self._now_ns()

            # If overwriting existing entry, adjust bytes
            if key in self._index:
                self._total_bytes -= self._index[key].size_bytes

            self._index[key] = CacheEntry(path=p, size_bytes=size, last_access_ns=now, freq=1, created_at_ns=now)
            self._total_bytes += size

            evicted: list[str] = []
            evicted += self._evict_as_needed()
            return p, evicted

    def _evict_as_needed(self) -> list[str]:
        evicted: list[str] = []
        while self._total_bytes > self.max_bytes and self._index:
            victim_key = self._pick_victim()
            if victim_key is None:
                break
            ent = self._index.pop(victim_key, None)
            if not ent:
                break
            self._total_bytes -= ent.size_bytes
            try:
                ent.path.unlink(missing_ok=True)
                self._prune_empty_dirs(ent.path.parent)
            except OSError:
                pass
            evicted.append(victim_key)
        return evicted

    def _pick_victim(self) -> str | None:
        items = list(self._index.items())
        if not items:
            return None
        if self.policy == "LRU":
            items.sort(key=lambda kv: kv[1].last_access_ns)
        else:  # LFU
            items.sort(key=lambda kv: (kv[1].freq, kv[1].last_access_ns))
        return items[0][0]

    def _prune_empty_dirs(self, start: Path) -> None:
        cur = start
        while True:
            if cur == self.root:
                return
            try:
                cur.rmdir()
            except OSError:
                return
            cur = cur.parent

    async def clear(self) -> None:
        async with self._lock:
            self._index.clear()
            self._total_bytes = 0
            try:
                shutil.rmtree(self.root)
            except FileNotFoundError:
                pass
            self.root.mkdir(parents=True, exist_ok=True)

