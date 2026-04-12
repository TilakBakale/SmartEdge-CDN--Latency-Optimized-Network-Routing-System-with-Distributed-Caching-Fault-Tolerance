from __future__ import annotations

import csv
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping


def _utc_ts() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())


@dataclass(frozen=True)
class CsvMetricWriter:
    path: Path
    fieldnames: list[str]

    def __post_init__(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            with self.path.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=self.fieldnames)
                w.writeheader()

    _lock: threading.Lock = threading.Lock()

    def write(self, row: Mapping[str, Any]) -> None:
        with self._lock:
            with self.path.open("a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=self.fieldnames)
                w.writerow(dict(row))


def requests_writer(metrics_dir: str | None = None) -> CsvMetricWriter:
    base = Path(metrics_dir or os.getenv("METRICS_DIR", "metrics"))
    return CsvMetricWriter(
        path=base / "requests.csv",
        fieldnames=[
            "ts_utc",
            "filename",
            "selected_edge",
            "edge_rtt_ms",
            "cache_status",
            "total_ms",
            "status_code",
        ],
    )


def edges_writer(metrics_dir: str | None = None) -> CsvMetricWriter:
    base = Path(metrics_dir or os.getenv("METRICS_DIR", "metrics"))
    return CsvMetricWriter(
        path=base / "edges.csv",
        fieldnames=[
            "ts_utc",
            "edge_id",
            "event",
            "filename",
            "bytes",
            "detail",
        ],
    )


def routing_writer(metrics_dir: str | None = None) -> CsvMetricWriter:
    base = Path(metrics_dir or os.getenv("METRICS_DIR", "metrics"))
    return CsvMetricWriter(
        path=base / "routing.csv",
        fieldnames=[
            "ts_utc",
            "filename",
            "selected_edge",
            "score",
            "latency_ms",
            "active_connections",
            "cache_hit_rate",
            "cache_locality",
            "state",
            "detail",
        ],
    )


def health_writer(metrics_dir: str | None = None) -> CsvMetricWriter:
    base = Path(metrics_dir or os.getenv("METRICS_DIR", "metrics"))
    return CsvMetricWriter(
        path=base / "health.csv",
        fieldnames=[
            "ts_utc",
            "edge",
            "state",
            "failures",
            "opened_until",
            "detail",
        ],
    )


def base_row() -> dict[str, Any]:
    return {"ts_utc": _utc_ts()}

