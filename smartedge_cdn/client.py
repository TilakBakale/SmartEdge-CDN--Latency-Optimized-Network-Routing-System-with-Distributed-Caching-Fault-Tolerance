from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import httpx


def main() -> int:
    p = argparse.ArgumentParser(description="SmartEdge CDN client (binary-safe downloader).")
    p.add_argument("--lb", required=True, help="Load balancer base URL, e.g. http://127.0.0.1:9000")
    p.add_argument("--file", required=True, help="Filename/path to request, e.g. hello.txt or videos/a.mp4")
    p.add_argument("--out", required=True, help="Output filename to save (will be saved to downloads/ folder)")
    args = p.parse_args()

    lb = args.lb.rstrip("/")
    url = f"{lb}/request/{args.file}"
    
    # Ensure all downloads go to downloads/ folder
    downloads_dir = Path("downloads")
    downloads_dir.mkdir(parents=True, exist_ok=True)
    out = downloads_dir / args.out
    out.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    with httpx.Client(timeout=60.0) as client:
        r = client.get(url)
        r.raise_for_status()
        out.write_bytes(r.content)
    total_ms = (time.perf_counter() - t0) * 1000.0

    selected_edge = r.headers.get("X-Selected-Edge", "-")
    cache = r.headers.get("X-Cache", "-")
    rtt = r.headers.get("X-Edge-RTT-ms", "-")
    source = r.headers.get("X-Source", "-")
    rtts_raw = r.headers.get("X-Edge-RTTs-ms", "")
    try:
        all_rtts = json.loads(rtts_raw) if rtts_raw else {}
    except json.JSONDecodeError:
        all_rtts = {}

    print(f"Saved: {out} ({out.stat().st_size} bytes)")
    if all_rtts:
        def sort_key(kv):
            v = kv[1]
            return (v is None, 1e18 if v is None else v)

        ordered = sorted(all_rtts.items(), key=sort_key)
        parts = []
        for k, v in ordered:
            parts.append(f"{k}={'DOWN' if v is None else str(v)+'ms'}")
        rtts_str = ", ".join(parts)
        print(f"Measured edge RTTs: {rtts_str}")
    print(f"Selected edge: {selected_edge} | edge RTT: {rtt}ms | cache: {cache} | source: {source} | total: {total_ms:.2f}ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

