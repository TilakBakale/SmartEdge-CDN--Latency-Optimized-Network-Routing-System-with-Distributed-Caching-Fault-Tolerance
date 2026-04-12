from __future__ import annotations

import asyncio
from collections import Counter, defaultdict
import json
import os
import time
from dataclasses import dataclass
import logging

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from smartedge_cdn.common.metrics import base_row, health_writer, requests_writer, routing_writer


ORIGIN_URL = os.getenv("ORIGIN_URL", "http://127.0.0.1:8000").rstrip("/")
EDGES = [e.strip().rstrip("/") for e in os.getenv("EDGES", "http://127.0.0.1:8001").split(",") if e.strip()]
RTT_TTL_MS = int(os.getenv("RTT_TTL_MS", "2000"))
MAX_EDGE_ATTEMPTS = int(os.getenv("MAX_EDGE_ATTEMPTS", "3"))
PING_TIMEOUT_S = float(os.getenv("PING_TIMEOUT_S", "0.75"))
STATS_TIMEOUT_S = float(os.getenv("STATS_TIMEOUT_S", "1.0"))

# Adaptive routing weights
W_LATENCY = float(os.getenv("W_LATENCY", "0.65"))
W_LOAD = float(os.getenv("W_LOAD", "0.20"))
W_HIT_RATE = float(os.getenv("W_HIT_RATE", "0.10"))
W_CACHE_SIZE = float(os.getenv("W_CACHE_SIZE", "0.05"))
LOCALITY_BONUS = float(os.getenv("LOCALITY_BONUS", "3.0"))  # Reduced from 25.0 for better edge distribution

# Circuit breaker
CB_FAILURE_THRESHOLD = int(os.getenv("CB_FAILURE_THRESHOLD", "3"))
CB_COOLDOWN_S = float(os.getenv("CB_COOLDOWN_S", "12.0"))

# Predictive caching
PREFETCH_ENABLED = os.getenv("PREFETCH_ENABLED", "1").strip() in ("1", "true", "True", "yes", "YES")
PREFETCH_INTERVAL_S = float(os.getenv("PREFETCH_INTERVAL_S", "8"))
PREFETCH_TOP_K = int(os.getenv("PREFETCH_TOP_K", "3"))

_req_csv = requests_writer()
_routing_csv = routing_writer()
_health_csv = health_writer()

app = FastAPI(title="SmartEdge Load Balancer", version="1.0.0")

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
_log = logging.getLogger("smartedge.lb")


@dataclass
class RttCacheEntry:
    rtt_ms: float
    ts_monotonic: float


_rtt_cache: dict[str, RttCacheEntry] = {}
_edges_lock = asyncio.Lock()
_cache_index: dict[str, set[str]] = defaultdict(set)  # filename -> {edge_url}
_popularity: Counter[str] = Counter()


@dataclass
class BreakerState:
    state: str = "CLOSED"  # CLOSED | OPEN | HALF_OPEN
    failures: int = 0
    opened_until: float = 0.0


_breaker: dict[str, BreakerState] = {e: BreakerState() for e in EDGES}
_prefetch_task: asyncio.Task | None = None


async def _measure_rtt(edge_url: str, client: httpx.AsyncClient) -> float:
    t0 = time.perf_counter()
    # Keep ping fast so down edges don't stall routing.
    r = await client.get(f"{edge_url}/ping", timeout=PING_TIMEOUT_S)
    r.raise_for_status()
    return (time.perf_counter() - t0) * 1000.0


async def _get_rtt(edge_url: str, client: httpx.AsyncClient) -> float:
    now = time.monotonic()
    ent = _rtt_cache.get(edge_url)
    if ent and (now - ent.ts_monotonic) * 1000.0 < RTT_TTL_MS:
        return ent.rtt_ms
    rtt = await _measure_rtt(edge_url, client)
    _rtt_cache[edge_url] = RttCacheEntry(rtt_ms=rtt, ts_monotonic=now)
    return rtt


async def _snapshot_rtts(client: httpx.AsyncClient) -> tuple[list[str], dict[str, float | None]]:
    async with _edges_lock:
        edges = list(EDGES)
    rtts = await asyncio.gather(*[_get_rtt(e, client) for e in edges], return_exceptions=True)
    out: dict[str, float | None] = {}
    for edge, r in zip(edges, rtts):
        if isinstance(r, Exception):
            out[edge] = None
        else:
            out[edge] = float(r)
    return edges, out


async def _edge_stats(edge_url: str, client: httpx.AsyncClient) -> dict[str, float]:
    try:
        r = await client.get(f"{edge_url}/stats", timeout=STATS_TIMEOUT_S)
        r.raise_for_status()
        d = r.json()
        return {
            "active_connections": float(d.get("active_connections", 0)),
            "cache_hit_rate": float(d.get("cache_hit_rate", 0.0)),
            "cache_bytes_ratio": float(d.get("cache_bytes", 0.0)) / max(1.0, float(d.get("cache_max_bytes", 1.0))),
        }
    except Exception:
        return {"active_connections": 0.0, "cache_hit_rate": 0.0, "cache_bytes_ratio": 0.0}


def _transition(edge: str, to_state: str, detail: str = "") -> None:
    b = _breaker[edge]
    if b.state != to_state:
        _log.info("circuit edge=%s %s->%s %s", edge, b.state, to_state, detail)
    b.state = to_state
    _health_csv.write(
        {
            **base_row(),
            "edge": edge,
            "state": b.state,
            "failures": b.failures,
            "opened_until": f"{b.opened_until:.2f}",
            "detail": detail,
        }
    )


def _eligible_edges() -> list[str]:
    now = time.monotonic()
    eligible: list[str] = []
    for e in EDGES:
        b = _breaker.setdefault(e, BreakerState())
        if b.state == "OPEN":
            if now >= b.opened_until:
                _transition(e, "HALF_OPEN", "cooldown elapsed")
                eligible.append(e)
            continue
        eligible.append(e)
    return eligible


def _mark_success(edge: str) -> None:
    b = _breaker.setdefault(edge, BreakerState())
    if b.state == "HALF_OPEN":
        b.failures = 0
        b.opened_until = 0.0
        _transition(edge, "CLOSED", "recovered")
    elif b.state == "CLOSED":
        b.failures = max(0, b.failures - 1)


def _mark_failure(edge: str, detail: str) -> None:
    b = _breaker.setdefault(edge, BreakerState())
    if b.state == "HALF_OPEN":
        b.failures = CB_FAILURE_THRESHOLD
    else:
        b.failures += 1
    if b.failures >= CB_FAILURE_THRESHOLD:
        b.opened_until = time.monotonic() + CB_COOLDOWN_S
        _transition(edge, "OPEN", detail)
    else:
        _transition(edge, "CLOSED", detail)


async def _prefetch_worker() -> None:
    if not PREFETCH_ENABLED:
        return
    while True:
        await asyncio.sleep(PREFETCH_INTERVAL_S)
        if not _popularity:
            continue
        hot = [f for f, _ in _popularity.most_common(max(1, PREFETCH_TOP_K))]
        async with httpx.AsyncClient(timeout=5.0) as client:
            for filename in hot:
                for edge in EDGES:
                    try:
                        await client.post(f"{edge}/prefetch/{filename}")
                    except Exception:
                        continue


@app.get("/health")
async def health() -> dict[str, object]:
    states = {e: _breaker.get(e, BreakerState()).state for e in EDGES}
    return {"status": "ok", "role": "load_balancer", "edges": EDGES, "states": states, "origin": ORIGIN_URL}


@app.on_event("startup")
async def _startup() -> None:
    global _prefetch_task
    for e in EDGES:
        _breaker.setdefault(e, BreakerState())
    if PREFETCH_ENABLED:
        _prefetch_task = asyncio.create_task(_prefetch_worker())


@app.on_event("shutdown")
async def _shutdown() -> None:
    global _prefetch_task
    if _prefetch_task:
        _prefetch_task.cancel()
        _prefetch_task = None


@app.post("/cache_event")
async def cache_event(payload: dict[str, str]):
    edge_id = payload.get("edge_id", "")
    edge_url_in = payload.get("edge_url", "")
    event = payload.get("event", "")
    filename = payload.get("filename", "")
    edge_url = edge_url_in if edge_url_in in EDGES else None
    if not edge_url and edge_id.startswith("edge"):
        p = edge_id.replace("edge", "")
        guess = f"http://127.0.0.1:800{p}"
        edge_url = guess if guess in EDGES else None
    if not edge_url or not filename:
        return {"status": "ignored"}
    if event == "ADD":
        _cache_index[filename].add(edge_url)
    elif event == "EVICT":
        _cache_index[filename].discard(edge_url)
    return {"status": "ok"}


@app.get("/request/{filename:path}")
async def request_file(filename: str):
    t0 = time.perf_counter()
    _popularity[filename] += 1

    async with httpx.AsyncClient(timeout=30.0) as client:
        attempts = 0
        last_exc: Exception | None = None
        selected_edge = ""
        selected_rtt = 0.0
        all_rtts: dict[str, float | None] = {}
        all_scores: dict[str, float] = {}
        selected_detail = {}

        while attempts < max(1, min(MAX_EDGE_ATTEMPTS, 10)):
            attempts += 1
            try:
                candidate_edges = _eligible_edges()
                if not candidate_edges:
                    raise HTTPException(status_code=503, detail="All edges in OPEN state")
                _, all_rtts = await _snapshot_rtts(client)
                reachable = {k: v for k, v in all_rtts.items() if v is not None}
                reachable = {k: v for k, v in reachable.items() if k in candidate_edges}
                if not reachable:
                    raise HTTPException(status_code=503, detail="All edges unreachable")
                for edge, rtt in reachable.items():
                    st = await _edge_stats(edge, client)
                    locality = 1.0 if edge in _cache_index.get(filename, set()) else 0.0
                    score = (
                        W_LATENCY * float(rtt)
                        + W_LOAD * st["active_connections"]
                        + W_CACHE_SIZE * (st["cache_bytes_ratio"] * 100.0)
                        - W_HIT_RATE * (st["cache_hit_rate"] * 100.0)
                        - (LOCALITY_BONUS if locality > 0 else 0.0)
                    )
                    all_scores[edge] = score
                selected_edge = min(all_scores, key=all_scores.get)
                selected_rtt = float(reachable[selected_edge])
                selected_detail = {"score": all_scores[selected_edge], "state": _breaker[selected_edge].state}
                r = await client.get(f"{selected_edge}/fetch/{filename}")
                # If edge is down/unhealthy, treat as failover.
                if r.status_code >= 500:
                    raise httpx.HTTPStatusError("edge 5xx", request=r.request, response=r)

                cache_status = r.headers.get("X-Cache", "-")
                source = r.headers.get("X-Source", "-")
                total_ms = (time.perf_counter() - t0) * 1000.0
                _mark_success(selected_edge)
                if cache_status in ("HIT", "MISS"):
                    _cache_index[filename].add(selected_edge)

                _log.info(
                    "request filename=%s selected=%s score=%.2f selected_rtt_ms=%.2f cache=%s source=%s all_rtts_ms=%s all_scores=%s",
                    filename,
                    selected_edge,
                    selected_detail["score"],
                    selected_rtt,
                    cache_status,
                    source,
                    json.dumps({k: (None if v is None else round(v, 2)) for k, v in all_rtts.items()}),
                    json.dumps({k: round(v, 2) for k, v in all_scores.items()}),
                )

                _req_csv.write(
                    {
                        **base_row(),
                        "filename": filename,
                        "selected_edge": selected_edge,
                        "edge_rtt_ms": f"{selected_rtt:.2f}",
                        "cache_status": cache_status,
                        "total_ms": f"{total_ms:.2f}",
                        "status_code": r.status_code,
                    }
                )
                _routing_csv.write(
                    {
                        **base_row(),
                        "filename": filename,
                        "selected_edge": selected_edge,
                        "score": f"{selected_detail['score']:.2f}",
                        "latency_ms": f"{selected_rtt:.2f}",
                        "active_connections": "",
                        "cache_hit_rate": "",
                        "cache_locality": "1" if selected_edge in _cache_index.get(filename, set()) else "0",
                        "state": _breaker[selected_edge].state,
                        "detail": json.dumps({"scores": {k: round(v, 2) for k, v in all_scores.items()}}),
                    }
                )

                if r.status_code == 404:
                    raise HTTPException(status_code=404, detail="File not found")
                if r.status_code >= 400:
                    raise HTTPException(status_code=502, detail=f"Edge error: {r.status_code}")

                async def iter_bytes():
                    yield r.content

                headers = {
                    "X-Selected-Edge": selected_edge,
                    "X-Edge-RTT-ms": f"{selected_rtt:.2f}",
                    "X-Edge-RTTs-ms": json.dumps({k: (None if v is None else round(v, 2)) for k, v in all_rtts.items()}),
                    "X-Edge-Scores": json.dumps({k: round(v, 2) for k, v in all_scores.items()}),
                    "X-Cache": cache_status,
                    "X-Source": source,
                }
                return StreamingResponse(iter_bytes(), media_type="application/octet-stream", headers=headers)

            except (httpx.RequestError, httpx.HTTPStatusError) as e:
                last_exc = e
                if selected_edge:
                    _mark_failure(selected_edge, repr(e))
                _log.warning("failover filename=%s failed_edge=%s error=%r", filename, selected_edge, e)
                continue

        raise HTTPException(status_code=503, detail=f"Failed to route request: {last_exc}")

