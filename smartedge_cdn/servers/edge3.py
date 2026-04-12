from __future__ import annotations

from pathlib import Path

from smartedge_cdn.config import EDGE3
from smartedge_cdn.servers.edge import EdgeRuntimeConfig, create_app


cfg = EdgeRuntimeConfig(
    edge_id=EDGE3.edge_id,
    port=EDGE3.port,
    origin_url=EDGE3.origin_url,
    lb_url=EDGE3.lb_url,
    latency_mode=EDGE3.latency_mode,
    base_latency_ms=EDGE3.base_latency_ms,
    base_latency_min_ms=EDGE3.base_latency_min_ms,
    base_latency_max_ms=EDGE3.base_latency_max_ms,
    jitter_ms=EDGE3.jitter_ms,
    cache_policy=EDGE3.cache_policy,
    cache_max_bytes=EDGE3.cache_max_bytes,
    cache_root=Path(f"edge_storage/{EDGE3.edge_id}").resolve(),
)

app = create_app(cfg)

