from __future__ import annotations

import asyncio
import os
import random
import time
from dataclasses import dataclass
import logging
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Response, Request
from fastapi.responses import FileResponse
from starlette.middleware.gzip import GZipMiddleware

from smartedge_cdn.common.cache import FileCache, Policy
from smartedge_cdn.common.metrics import base_row, edges_writer


@dataclass(frozen=True)
class EdgeRuntimeConfig:
    edge_id: str
    port: int
    origin_url: str

    latency_mode: str
    base_latency_ms: int
    base_latency_min_ms: int
    base_latency_max_ms: int
    jitter_ms: int

    cache_policy: Policy
    cache_max_bytes: int
    cache_root: Path
    lb_url: str | None = None
    enable_gzip: bool = False


def _env_policy() -> Policy:
    return "LFU" if os.getenv("CACHE_POLICY", "LRU").strip().upper() == "LFU" else "LRU"


def runtime_config_from_env() -> EdgeRuntimeConfig:
    edge_id = os.getenv("EDGE_ID", "edge1").strip()
    port = int(os.getenv("EDGE_PORT", "8001"))
    origin_url = os.getenv("ORIGIN_URL", "http://127.0.0.1:8000").rstrip("/")
    lb_url = os.getenv("LB_URL", "").strip().rstrip("/") or None
    latency_mode = os.getenv("EDGE_LATENCY_MODE", "static").strip().lower()
    base_latency_ms = int(os.getenv("EDGE_BASE_LATENCY_MS", "20"))
    base_latency_min_ms = int(os.getenv("EDGE_BASE_LATENCY_MIN_MS", "10"))
    base_latency_max_ms = int(os.getenv("EDGE_BASE_LATENCY_MAX_MS", "200"))
    jitter_ms = int(os.getenv("EDGE_JITTER_MS", "15"))
    cache_policy = _env_policy()
    cache_max_bytes = int(os.getenv("CACHE_MAX_BYTES", "5000000"))
    cache_root = Path(os.getenv("EDGE_CACHE_ROOT", f"edge_storage/{edge_id}")).resolve()
    enable_gzip = os.getenv("EDGE_ENABLE_GZIP", "0").strip() in ("1", "true", "True", "yes", "YES")

    return EdgeRuntimeConfig(
        edge_id=edge_id,
        port=port,
        origin_url=origin_url,
        lb_url=lb_url,
        latency_mode=latency_mode,
        base_latency_ms=base_latency_ms,
        base_latency_min_ms=base_latency_min_ms,
        base_latency_max_ms=base_latency_max_ms,
        jitter_ms=jitter_ms,
        cache_policy=cache_policy,
        cache_max_bytes=cache_max_bytes,
        cache_root=cache_root,
        enable_gzip=enable_gzip,
    )


def create_app(cfg: EdgeRuntimeConfig) -> FastAPI:
    cache = FileCache(root=cfg.cache_root, max_bytes=cfg.cache_max_bytes, policy=cfg.cache_policy)
    edges_csv = edges_writer()

    app = FastAPI(title=f"SmartEdge Edge ({cfg.edge_id})", version="1.0.0")
    if cfg.enable_gzip:
        app.add_middleware(GZipMiddleware, minimum_size=512)

    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
    log = logging.getLogger(f"smartedge.edge.{cfg.edge_id}")

    stats_lock = asyncio.Lock()
    active_connections = 0
    hit_count = 0
    miss_count = 0
    total_requests = 0
    last_simulated_latency_ms: int | None = None

    inflight: dict[str, asyncio.Future[Path]] = {}
    inflight_lock = asyncio.Lock()

    async def notify_lb(event: str, filename: str) -> None:
        if not cfg.lb_url:
            return
        payload = {"edge_id": cfg.edge_id, "edge_url": f"http://127.0.0.1:{cfg.port}", "event": event, "filename": filename}
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                await client.post(f"{cfg.lb_url}/cache_event", json=payload)
        except Exception:
            return

    async def simulate_latency() -> None:
        nonlocal last_simulated_latency_ms
        if cfg.latency_mode == "random":
            lo = min(cfg.base_latency_min_ms, cfg.base_latency_max_ms)
            hi = max(cfg.base_latency_min_ms, cfg.base_latency_max_ms)
            base_ms = random.randint(lo, hi)
        else:
            base_ms = cfg.base_latency_ms

        delay_ms = max(0, base_ms + random.randint(-cfg.jitter_ms, cfg.jitter_ms))
        last_simulated_latency_ms = delay_ms
        await asyncio.sleep(delay_ms / 1000.0)

    @app.get("/stats")
    async def stats() -> dict[str, object]:
        async with stats_lock:
            hits = hit_count
            misses = miss_count
            total = total_requests
            active = active_connections
            last_lat = last_simulated_latency_ms
        hit_rate = (hits / (hits + misses)) if (hits + misses) > 0 else 0.0
        return {
            "edge_id": cfg.edge_id,
            "port": cfg.port,
            "active_connections": active,
            "requests_total": total,
            "cache_hits": hits,
            "cache_misses": misses,
            "cache_hit_rate": hit_rate,
            "cache_bytes": cache.total_bytes,
            "cache_max_bytes": cfg.cache_max_bytes,
            "cache_items": cache.item_count,
            "cache_policy": cfg.cache_policy,
            "latency_mode": cfg.latency_mode,
            "last_simulated_latency_ms": last_lat,
            "inflight": len(inflight),
        }

    async def ensure_cached(filename: str) -> Path:
        cached_path = await cache.get_path_and_touch(filename)
        if cached_path is not None:
            return cached_path

        async with inflight_lock:
            existing = inflight.get(filename)
            if existing is not None:
                return await existing
            fut: asyncio.Future[Path] = asyncio.get_running_loop().create_future()
            inflight[filename] = fut

        try:
            origin_url = f"{cfg.origin_url}/get/{filename}"
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.get(origin_url)
            if r.status_code == 404:
                raise HTTPException(status_code=404, detail="File not found (origin)")
            if r.status_code >= 400:
                raise HTTPException(status_code=502, detail=f"Origin error: {r.status_code}")

            path, evicted = await cache.put_bytes(filename, r.content)
            await notify_lb("ADD", filename)
            for k in evicted:
                await notify_lb("EVICT", k)
            fut.set_result(path)
            return path
        except Exception as e:
            if not fut.done():
                fut.set_exception(e)
            raise
        finally:
            async with inflight_lock:
                inflight.pop(filename, None)

    @app.get("/health")
    async def health() -> dict[str, str | int]:
        return {"status": "ok", "role": "edge", "edge_id": cfg.edge_id, "port": cfg.port}

    @app.get("/ping")
    async def ping() -> Response:
        nonlocal active_connections, total_requests
        async with stats_lock:
            active_connections += 1
            total_requests += 1
        try:
            await simulate_latency()
            return Response(content=b"pong", media_type="text/plain")
        finally:
            async with stats_lock:
                active_connections -= 1

    @app.get("/fetch/{filename:path}")
    async def fetch(filename: str, request: Request):
        nonlocal active_connections, hit_count, miss_count, total_requests
        async with stats_lock:
            active_connections += 1
            total_requests += 1
        await simulate_latency()
        t0 = time.perf_counter()

        try:
            cached_path = await cache.get_path_and_touch(filename)
            if cached_path is not None:
                async with stats_lock:
                    hit_count += 1
                log.info("HIT filename=%s bytes=%s", filename, cached_path.stat().st_size)
                edges_csv.write(
                    {
                        **base_row(),
                        "edge_id": cfg.edge_id,
                        "event": "HIT",
                        "filename": filename,
                        "bytes": cached_path.stat().st_size,
                        "detail": f"{int((time.perf_counter()-t0)*1000)}ms",
                    }
                )
                return FileResponse(
                    path=str(cached_path),
                    filename=Path(filename).name,
                    media_type="application/octet-stream",
                    headers={"X-Cache": "HIT", "X-Edge-Id": cfg.edge_id, "X-Source": "edge_cache"},
                )

            async with stats_lock:
                miss_count += 1

            # For Range requests: we still ensure full object is cached; FileResponse will serve 206.
            _ = request.headers.get("range")
            path = await ensure_cached(filename)

            edges_csv.write(
                {
                    **base_row(),
                    "edge_id": cfg.edge_id,
                    "event": "MISS",
                    "filename": filename,
                    "bytes": path.stat().st_size,
                    "detail": f"origin_fetch_dedup; {int((time.perf_counter()-t0)*1000)}ms",
                }
            )

            return FileResponse(
                path=str(path),
                filename=Path(filename).name,
                media_type="application/octet-stream",
                headers={"X-Cache": "MISS", "X-Edge-Id": cfg.edge_id, "X-Source": "origin_via_edge"},
            )
        finally:
            async with stats_lock:
                active_connections -= 1

    @app.post("/prefetch/{filename:path}")
    async def prefetch(filename: str):
        path = await ensure_cached(filename)
        log.info("PREFETCH filename=%s bytes=%s", filename, path.stat().st_size)
        edges_csv.write(
            {**base_row(), "edge_id": cfg.edge_id, "event": "PREFETCH", "filename": filename, "bytes": path.stat().st_size, "detail": "ok"}
        )
        return {"status": "ok", "edge_id": cfg.edge_id, "filename": filename}

    return app


app = create_app(runtime_config_from_env())

