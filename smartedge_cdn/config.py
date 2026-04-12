from __future__ import annotations

from dataclasses import dataclass

from smartedge_cdn.common.cache import Policy


@dataclass(frozen=True)
class EdgeConfig:
    edge_id: str
    port: int
    origin_url: str = "http://127.0.0.1:8000"
    lb_url: str = "http://127.0.0.1:9000"

    # Latency simulation
    latency_mode: str = "static"  # "static" | "random"
    base_latency_ms: int = 20
    base_latency_min_ms: int = 10
    base_latency_max_ms: int = 200
    jitter_ms: int = 15

    # Cache
    cache_policy: Policy = "LRU"
    cache_max_bytes: int = 5_000_000


# Default edge instances. Edit these values once, then just run:
# - uvicorn smartedge_cdn.servers.edge1:app --port 8001
# - uvicorn smartedge_cdn.servers.edge2:app --port 8002
# - uvicorn smartedge_cdn.servers.edge3:app --port 8003
# Latency modes: "static" (fixed base_latency_ms) or "random" (variable between min/max with jitter)
# Updated to make edge latencies more competitive and similar for better load distribution
EDGE1 = EdgeConfig(
    edge_id="edge1",
    port=8001,
    latency_mode="random",
    base_latency_ms=50,
    base_latency_min_ms=45,
    base_latency_max_ms=75,
    jitter_ms=5,
)
EDGE2 = EdgeConfig(
    edge_id="edge2",
    port=8002,
    latency_mode="random",
    base_latency_ms=65,
    base_latency_min_ms=50,
    base_latency_max_ms=90,
    jitter_ms=8,
)
EDGE3 = EdgeConfig(
    edge_id="edge3",
    port=8003,
    latency_mode="random",
    base_latency_ms=85,
    base_latency_min_ms=70,
    base_latency_max_ms=110,
    jitter_ms=10,
)


DEFAULT_EDGES = [EDGE1, EDGE2, EDGE3]

