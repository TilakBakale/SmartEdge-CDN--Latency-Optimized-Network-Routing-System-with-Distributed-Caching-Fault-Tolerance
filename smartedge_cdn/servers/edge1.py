from __future__ import annotations

from pathlib import Path

from smartedge_cdn.config import EDGE1
from smartedge_cdn.servers.edge import EdgeRuntimeConfig, create_app


cfg = EdgeRuntimeConfig(
    edge_id=EDGE1.edge_id,
    port=EDGE1.port,
    origin_url=EDGE1.origin_url,
    lb_url=EDGE1.lb_url,
    latency_mode=EDGE1.latency_mode,
    base_latency_ms=EDGE1.base_latency_ms,
    base_latency_min_ms=EDGE1.base_latency_min_ms,
    base_latency_max_ms=EDGE1.base_latency_max_ms,
    jitter_ms=EDGE1.jitter_ms,
    cache_policy=EDGE1.cache_policy,
    cache_max_bytes=EDGE1.cache_max_bytes,
    cache_root=Path(f"edge_storage/{EDGE1.edge_id}").resolve(),
)

app = create_app(cfg)

