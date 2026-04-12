from __future__ import annotations

from pathlib import Path

from smartedge_cdn.config import EDGE2
from smartedge_cdn.servers.edge import EdgeRuntimeConfig, create_app


cfg = EdgeRuntimeConfig(
    edge_id=EDGE2.edge_id,
    port=EDGE2.port,
    origin_url=EDGE2.origin_url,
    lb_url=EDGE2.lb_url,
    latency_mode=EDGE2.latency_mode,
    base_latency_ms=EDGE2.base_latency_ms,
    base_latency_min_ms=EDGE2.base_latency_min_ms,
    base_latency_max_ms=EDGE2.base_latency_max_ms,
    jitter_ms=EDGE2.jitter_ms,
    cache_policy=EDGE2.cache_policy,
    cache_max_bytes=EDGE2.cache_max_bytes,
    cache_root=Path(f"edge_storage/{EDGE2.edge_id}").resolve(),
)

app = create_app(cfg)

