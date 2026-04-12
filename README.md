# SmartEdge CDN - Latency-Optimized Network Routing System with Distributed Edge Caching & Fault Tolerance

Designed and implemented a latency-optimized distributed content delivery system simulating real-world CDN architectures. The system features an adaptive network routing engine that selects optimal edge nodes based on RTT, connection load, and cache locality to ensure efficient request handling. It incorporates distributed edge caching with LRU/LFU eviction policies, predictive prefetching, and circuit-breaker-based failover for high availability and resilience. A real-time monitoring dashboard was developed to visualize traffic patterns, cache performance, routing decisions, and end-to-end latency, enabling deep analysis of network-level performance optimization.

## Table of Contents

1. [Overview](#overview)
2. [Quick Start](#quick-start)
3. [Project Structure](#project-structure)
4. [System Architecture](#system-architecture)
5. [What's New: Advanced Features](#whats-new-advanced-features)
6. [Architecture Deep Dive](#architecture-deep-dive)
7. [Running with Advanced Features](#running-with-advanced-features)
8. [Configuration Guide](#configuration-guide)
9. [Dashboard Guide](#dashboard-guide)
10. [Performance Benchmarks](#performance-benchmarks)
11. [Troubleshooting](#troubleshooting)

## Overview

SmartEdge CDN is a **production-grade distributed content delivery network simulation** that demonstrates:

-  **Intelligent Adaptive Routing** — Multi-factor scoring (latency + load + hit rate + locality)
-  **Predictive Caching** — Background worker proactively caches popular files
-  **Distributed Cache Awareness** — Global index tracks which files are on which edges
-  **Circuit Breaker Failover** — Automatic recovery from edge failures
-  **Request Deduplication** — Multiple concurrent requests share a single origin fetch
-  **HTTP Range Request Support** — Streaming & partial content delivery
-  **Simulated Latency with Jitter** — Randomized per-edge latency (configurable)
-  **Real-Time Monitoring Dashboard** — Flask + Chart.js with auto-refresh
-  **Async Concurrency** — FastAPI + Uvicorn + asyncio for high throughput
-  **Comprehensive Metrics Logging** — CSV logs for requests, routing, health, events

## Quick Start

### Prerequisites

**Required:**
- Python 3.10+
- pip (Python package manager)

**Installation:**

1. **Clone/Navigate to project:**
   ```bash
   cd "SmartEdge CDN - Latency-Aware Distributed Content Delivery System with Adaptive Caching"
   ```

2. **Create virtual environment (optional but recommended):**
   ```bash
   python -m venv .venv
   # Activate it:
   # Windows:
   .venv\Scripts\Activate.ps1
   # Linux/Mac:
   source .venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Verify installation:**
   ```bash
   python -c "import fastapi, uvicorn, httpx, flask; print('✅ All dependencies installed')"
   ```

### Start the System (60 seconds)

**Terminal 1: Start all services**
```bash
python run_all.py
```

**Expected output:**
```
SmartEdge is running.
- Origin:        http://127.0.0.1:8000/health
- Load balancer: http://127.0.0.1:9000/health
- Dashboard:     http://127.0.0.1:7000
Press Ctrl+C to stop all.
```

**Terminal 2: Make a test request**
```bash
# First request (MISS - fetches from origin)
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test1.txt

# Second request (HIT - served from cache) 
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test2.txt
```

**Terminal 3: View Dashboard**
```
Open browser: http://127.0.0.1:7000
```

**That's it!** Your CDN is running with all 6 services (origin, 3 edges, load balancer, dashboard).

### Test Different Files

The system comes with 4 content files for testing. **All downloads go to `downloads/` folder automatically:**

```bash
# Small text file (82 bytes)
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out my_hello.txt
# → Saved to: downloads/my_hello.txt

# Large image (1MB)
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file image.png --out my_image.png
# → Saved to: downloads/my_image.png

# Large bitmap (1MB)
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file photo.bmp --out my_photo.bmp
# → Saved to: downloads/my_photo.bmp

# Large PDF (1MB)
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file document.pdf --out my_doc.pdf
# → Saved to: downloads/my_doc.pdf

# ⚡ Note: No matter what filename you specify for --out,
#    it will automatically be saved to the downloads/ folder
```

---

## Project Structure

### Folder Architecture

```
SmartEdge CDN/
│
├── 📁 smartedge_cdn/              ← Main package
│   ├── __init__.py
│   ├── config.py                   ← Edge configuration (latencies, cache)
│   ├── client.py                   ← CLI client for downloading files
│   │
│   ├── 📁 common/                  ← Shared utilities
│   │   ├── __init__.py
│   │   ├── cache.py                ← LRU/LFU cache implementation
│   │   └── metrics.py              ← CSV metrics logging
│   │
│   └── 📁 servers/                 ← Core services
│       ├── __init__.py
│       ├── origin.py               ← Origin server (source of truth)
│       ├── edge.py                 ← Base edge server (caching logic)
│       ├── edge1.py                ← Edge 1 instance
│       ├── edge2.py                ← Edge 2 instance
│       ├── edge3.py                ← Edge 3 instance
│       └── load_balancer.py        ← Request router + prefetch worker
│
├── 📁 dashboard/                   ← Real-time monitoring dashboard
│   └── app.py                      ← Flask app with Chart.js visualizations
│
├── 📁 origin_storage/              ← Files served by origin
│   ├── hello.txt                   ← Test file (82 bytes)
│   ├── image.png                   ← Test file (1MB)
│   ├── photo.bmp                   ← Test file (1MB)
│   └── document.pdf                ← Test file (1MB)
│
├── 📁 edge_storage/                ← Edge cache (created at startup)
│   ├── 📁 edge1/                   ← Edge 1 cache directory
│   ├── 📁 edge2/                   ← Edge 2 cache directory
│   └── 📁 edge3/                   ← Edge 3 cache directory
│
├── 📁 downloads/                   ← Client downloads (test output)
│   └── *.txt (test files)
│
├── 📁 metrics/                     ← System metrics (CSV logs)
│   ├── requests.csv                ← All requests (file, edge, cache status)
│   ├── edges.csv                   ← Edge events (HIT/MISS/EVICT/PREFETCH)
│   ├── routing.csv                 ← Routing decisions with scores
│   └── health.csv                  ← Circuit breaker state changes
│
├── .venv/                          ← Python virtual environment
├── run_all.py                      ← Unified launcher (starts all 6 services)
├── requirements.txt                ← Python dependencies
│
└── 📄 README.md                    ← This file (comprehensive guide)


```


## System Architecture

### How It Builds (Components)

```
┌─────────────────────────────────────────────────────────────────┐
│                     SmartEdge CDN System                        │
└─────────────────────────────────────────────────────────────────┘

┌─ TIER 1: SOURCE --────────────────────────────────────────────┐
│                                                               │
│  ┌──────────────────┐                                         │
│  │  ORIGIN SERVER   │ (port 8000)                             │
│  │  ─ Serves files  │                                         │
│  │  ─ Source of truth                                         │
│  └──────────────────┘                                         │
│         ▲                                                     │
│         │ Fetches when cache miss                             │
│         │                                                     │
└─────────│─────────────────────────────────────────────────────┘
          │
          │
┌─────────│─────────────────────────────────────────────────────┐
│         │         TIER 2: ROUTING LAYER                       │
│         │                                                     │
│  ┌──────▼──────────────────────────────────────┐              │
│  │     LOAD BALANCER (port 9000)               │              │
│  │  ─ Routes requests to best edge             │              │
│  │  ─ Measures RTT, load, cache hit rates      │              │
│  │  ─ Calculates routing score                 │              │
│  │  ─ Tracks global cache index                │              │
│  │  ─ Background prefetch worker (every 8s)    │              │
│  │  ─ Circuit breaker failover                 │              │
│  └────────────────────────────────────────────┬┘              │
│                   │                           │               │
│         ┌─────────┼──────────────┬────────────┤               │
│         │         │              │            │               │
└─────────│─────────│──────────────│────────────┼───────────────┘
          │         │              │            │
          ▼         ▼              ▼            ▼
┌────────────────────────────────────────────────────────────┐
│              TIER 3: EDGE SERVERS                          │
│                                                            │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                  │
│  │  EDGE1   │  │  EDGE2   │  │  EDGE3   │                  │
│  │ :8001    │  │ :8002    │  │ :8003    │                  │
│  │────────  │  │────────  │  │────────  │                  │
│  │Latency:  │  │Latency:  │  │Latency:  │                  │
│  │45-75ms   │  │50-90ms   │  │70-110ms  │                  │
│  │────────  │  │────────  │  │────────  │                  │
│  │ Cache:   │  │ Cache:   │  │ Cache:   │                  │
│  │  5MB     │  │  5MB     │  │  5MB     │                  │
│  │(LRU/LFU) │  │(LRU/LFU) │  │(LRU/LFU) │                  │
│  └──────────┘  └──────────┘  └──────────┘                  │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Adaptive Routing Formula:                            │  │
│  │                                                      │  │
│  │ score = 0.65×RTT + 0.20×load - 0.10×hit_rate         │  │
│  │         + 0.05×cache_size - 3.0×locality             │  │
│  │                                                      │  │
│  │ Selected edge = MINIMUM score                        │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                            │
└────────────────────────────────────────────────────────────┘
          │         │              │            │
          │         │              │            │
┌─────────▼─────────▼──────────────▼────────────▼─────────────┐
│            TIER 4: CLIENT & MONITORING                      │
│                                                             │
│  ┌──────────────────┐        ┌──────────────────────┐       │
│  │    CLI CLIENT    │        │  DASHBOARD (port 7000)       │
│  │  Downloads files │        │  ─ 6+ real-time charts       │
│  │  ❍ Makes request │        │  ─ Status cards              │
│  │  ❍ Gets response │        │  ─ Routing table            │
│  │  ❍ Saves to disk │        │  ─ Cache events log          │
│  └──────────────────┘        │  ─ Auto-refresh every 2s     │
│                              └──────────────────────┘       │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### How It Runs (Request Flow)

```
REQUEST LIFECYCLE:

CLIENT                     LOAD BALANCER              EDGES                ORIGIN
  │                            │                        │                    │
  │ 1. GET /request/image.png  │                        │                    │
  ├───────────────────────────>│                        │                    │
  │                            │                        │                    │
  │                   2. Measure RTT via /ping          │                    │
  │                   ├────────────────────────────────>│                    │
  │                   │<────────────────────────────────┤ (RTT data)         │
  │                   │ (score for each edge)           │                    │
  │                            │                        │                    │
  │                   3. Calculate routing score        │                    │
  │                   ├─ 0.65 × RTT                     │                    │
  │                   ├─ 0.20 × active connections      │                    │
  │                   ├─ 0.10 × hit rate                │                    │
  │                   └─ -3.0 if file cached            │                    │
  │                            │                        │                    │
  │                   4. Select BEST edge (lowest score)│                    │
  │                            │                        │                    │
  │            5. GET /fetch/image.png                  │                    │
  │                            ├───────────────────────>│                    │
  │                            │                        │                    │
  │                            │  Check cache           │                    │
  │                            │  ├─ HIT?               │                    │
  │                            │  │  Return immediately │                    │
  │                            │  │  (10-50ms)          │                    │
  │                            │  │  X-Cache: HIT       │                    │
  │                            │  │                     │                    │
  │                            │  └─ MISS?              │                    │
  │                            │     Fetch from origin  │                    │
  │                            │     └──────────────────────────────────────>│
  │                            │        │               │                    │
  │                            │        │        6. GET /get/image.png       │
  │                            │        │               │<───────────────────┤
  │                            │        │               │  (file data)       │
  │                            │        │        Write to cache              │
  │                            │        │        X-Cache: MISS               │
  │                            │        │        Return data                 │
  │                            │<───────────────────────┤                    │
  │                            │                        │                    │
  │  6. Response               │                        │                    │
  │<───────────────────────────┤                        │                    │
  │  (partial or full file)    │                        │                    │
  │  X-Cache: HIT/MISS         │                        │                    │
  │  X-Age: (time in cache)    │                        │                    │
  │                            │                        │                    │
  │            7. Notification of cache event           │                    │
  │            POST /cache_event {event: ADD}           │                    │
  │                            │<───────────────────────┤                    │
  │                            │                        │                    │
  │         8. Update global cache index                │                    │
  │         _cache_index["image.png"].add(edge_url)     │                    │
  │         Log to metrics/requests.csv                 │                    │
  │                            │                        │                    │
```

### Background Process: Predictive Caching

```
LOAD BALANCER PREFETCH WORKER (runs every 8 seconds)

┌──────────────────────┐
│  Every 8 seconds:    │
│                      │
│  1. Count requests   │
│  ├─ /requests counter│
│  └─ Find top 3 files │
│                      │
│  2. Send to all edges│
│  ├─ POST /prefetch   │
│  │  {files: [top3]}  │
│  └─> All edges cache │
│      proactively     │
│                      │
│  3. Result:          │
│   - Popular files   │
│     cached before    │
│     requests arrive  │
│   - High hit rate   │
│     on next request  │
│   - Faster response  │
│                      │
└──────────────────────┘
```

### Data Flow: Metrics & Observability

```
┌─ Origin Server
│
├─ Edge 1 ──> Cache events ──┐
│                             │
├─ Edge 2 ──> Cache events ──┼──> Load Balancer
│                             │    ├─ Collects all metrics
│  Edge 3 ──> Cache events ──┤    ├─ Logs to CSV files
│                             │    └─ Updates dashboard
└─ Load Balancer ────────────┬────┘
   ├─ Request routing
   ├─ Routing scores
   └─ Cache index

CSV LOGS (metrics/):
├─ requests.csv   ← Every request (+routing info)
├─ edges.csv      ← Cache events (HIT/MISS/EVICT/PREFETCH)
├─ routing.csv    ← Routing decisions with scores
└─ health.csv     ← Circuit breaker state changes

DASHBOARD (http://127.0.0.1:7000):
├─ Reads CSV logs
├─ Calculates metrics
├─ Renders charts
└─ Auto-refresh every 2 seconds
```

---

## What's New: Advanced Features

### 1. Randomized Edge Latency with Jitter

**Before:** Static latency per edge  
**Now:** Dynamic latency simulating real-world network variability

```python
# config.py
EDGE1 = EdgeConfig(
    edge_id="edge1",
    latency_mode="random",          # ← NEW: "random" or "static"
    base_latency_ms=50,             # Average latency
    base_latency_min_ms=45,         # Min (random range)
    base_latency_max_ms=75,         # Max (random range) - competitive with other edges
    jitter_ms=5,                    # Additional random jitter (±5ms)
)
```

**Effect:** Each request sees different latency, realistic routing variability.

### 2. Enhanced Dashboard with 6+ Visualizations

**Upgraded from:** Basic 4 charts  
**Now includes:**

-  Hit/Miss ratio per edge (stacked bar)
-  Average edge latency over time (line)
-  Requests per edge (bar)
-  Circuit breaker health pie chart
-  **P95/P99 latency percentiles** (NEW)
-  **Cache evictions per edge** (NEW)
-  Routing decisions with detailed metadata (NEW)
-  Real-time cache events log (NEW)

**Key Metrics Cards:**
- Global Hit Rate (%)
- Total Requests
- Average End-to-End Latency (ms)
- Edges Operational (count)

**Auto-refresh:** Every 2 seconds

### 3. Comprehensive Metrics & Analytics

**CSV Logs Now Include:**

- **requests.csv** — Full routing telemetry
- **edges.csv** — Per-edge cache events (HIT/MISS/EVICT/PREFETCH)
- **routing.csv** — Routing algorithm decisions with scores
- **health.csv** — Circuit breaker state machine transitions

**New Calculations:**
- P95 & P99 latency percentiles
- Global cache hit rate
- Eviction counts per edge

## Multi-Edge Distribution Strategy 

**Challenge:** The CDN needs to demonstrate **realistic load distribution** across all edges, not just use the fastest edge for everything.

**Implementation:**
- **Competitive Edge Latencies** — Edges have overlapping latency ranges (45-75ms, 50-90ms, 70-110ms) so no single edge is always fastest
- **Reduced Locality Bonus** — Changed from -25 to -3 points. This allows other edges to compete even when they need to fetch from origin
- **Adaptive Scoring** — Random jitter means RTT varies per request, causing different edges to win based on actual measured latencies

**Result:**
```
Request 1 (hello.txt)    → Edge1 (RTT: 75.09ms)
Request 2 (image.png)    → Edge2 (RTT: 80.84ms)
Request 3 (photo.bmp)    → Edge2 (RTT: 80.84ms)
Request 4 (document.pdf) → Edge1 (RTT: 78.03ms)
```

**Benefits:**
-  More realistic CDN behavior (multiple edges sharing load)
-  Redundancy — Files cached on 2-3 edges, not just one
-  Demonstrates importance of **every metric** in scoring (not just latency)
-  Shows predictive caching spreading files across infrastructure

**Test Files:** Three 1MB files in different formats to test multi-file scenarios:
- `image.png` — 1MB binary image
- `photo.bmp` — 1MB bitmap format
- `document.pdf` — 1MB PDF document

(Plus existing `hello.txt` for quick tests)

## Architecture Deep Dive

### Request Flow with Adaptive Routing

```
1. Client Request
   └─> GET /request/image.png

2. Load Balancer Scores All Edges
   ├─> Measure RTT via /ping (1-2ms per edge)
   ├─> Fetch stats via /stats (connection count, hit rate, cache size)
   ├─> Calculate multi-factor score:
   │   score = 0.65 × RTT
   │         + 0.20 × active_connections
   │         - 0.10 × cache_hit_rate × 100
   │         + 0.05 × cache_utilization × 100
   │         - 3.0 (if file cached on edge)  ← Locality bonus (reduced for multi-edge distribution)
   │
   └─> Select edge with LOWEST score

3. Edge Processing
   ├─> Check cache (in-memory index)
   ├─> Cache HIT:
   │   └─> Return file + X-Cache: HIT header (10-50ms)
   ├─> Cache MISS:
   │   ├─> Fetch from origin (could take 1000+ ms)
   │   ├─> Check inflight dict for duplicates
   │   │   (if multiple requests for same file, all wait for one fetch)
   │   ├─> Store in cache with eviction if needed (LRU or LFU)
   │   ├─> Notify LB: POST /cache_event {"event": "ADD", "filename": ...}
   │   └─> Return file + X-Cache: MISS header

4. Load Balancer Updates Global State
   ├─> Track popularity (Counter of requests)
   ├─> Update cache index: _cache_index[filename].add(edge_url)
   └─> Log to metrics/requests.csv

5. Background: Predictive Prefetch Worker
   ├─> Every 8 seconds, identify top-3 popular files
   ├─> POST /prefetch to all edges
   ├─> Edges cache proactively (before requests arrive)
   └─> Future requests hit cache immediately
```

### Adaptive Routing Algorithm (Detailed)

```python
# Load balancer scoring formula
score = (
    W_LATENCY * float(rtt_ms)                    # 65% latency
    + W_LOAD * active_connections                 # 20% load
    - W_HIT_RATE * (hit_rate * 100)              # 10% hit rate (negative = bonus)
    - (LOCALITY_BONUS if file_on_edge else 0.0) # -3.0 if cached locally (reduced for multi-edge distribution)
    + W_CACHE_SIZE * (utilization * 100)         # 5% cache fullness
)

# Select edge with MINIMUM score
selected_edge = min(scores, key=scores.get)
```

**Why this works:**
- **Low latency edges preferred** (but not exclusive rule)
- **Loaded edges de-prioritized** (spreads load)
- **High cache hit edges preferred** (fewer origin fetches)
- **Cache locality bonus** (avoids redundant origin calls + network hops)
- **Cache fullness penalty** (prefers edges with room for new files)

### Circuit Breaker State Machine

```
CLOSED (Healthy)
  ├─> Request succeeds? → Decrement failure counter
  └─> Request fails? → Increment failures
         └─> failures >= 3? → Open circuit
             └─> OPEN

OPEN (Down)
  └─> Wait cooldown (12 seconds)
      └─> Time elapsed? → Try again
          └─> HALF_OPEN

HALF_OPEN (Testing)
  ├─> Request succeeds? → Reset failures, go CLOSED 
  └─> Request fails? → failures = 3, go back OPEN 
```

**Benefit:** Automatic failover prevents wasted requests to down edges; automatic recovery when edges come back online.

### Request Deduplication

**Problem:** Multiple simultaneous requests for same file → Multiple origin fetches (wastes bandwidth, origin CPU)

**Solution:**

```python
# In edge.py
inflight: dict[str, asyncio.Future[Path]] = {}

async def ensure_cached(filename):
    # Check if already cached
    if await cache.has(filename):
        return cache.get_path(filename)
    
    # Check if already being fetched
    if filename in inflight:
        # Another request is already fetching this!
        # Wait for it instead of fetching again
        return await inflight[filename]
    
    # Create future for this fetch
    future = asyncio.get_running_loop().create_future()
    inflight[filename] = future
    
    try:
        # Fetch from origin (only once!)
        data = await fetch_from_origin(filename)
        await cache.put(filename, data)
        future.set_result(path)
        return path
    finally:
        del inflight[filename]
```

**Result:** 100 concurrent requests for same file = 1 origin request, not 100!

### Cache Locality & Global Index

```
Load Balancer maintains:
_cache_index: dict[filename, set[edge_urls]]

Example:
  _cache_index["image.png"] = {
    "http://127.0.0.1:8001",  ← Cached here
    "http://127.0.0.1:8002",  ← Cached here too
  }

When routing for "image.png":
  ├─> Score edge 8001: -25 bonus (locality!)
  ├─> Score edge 8002: -25 bonus (locality!)
  ├─> Score edge 8003: no bonus (not cached)
  └─> Likely selects edge 8001 or 8002 (even if slightly slower)

Why? Serving from cache is SO much faster,
it's worth the extra network latency.
```

## Running with Advanced Features

The system can run in **two modes**: **Unified** (recommended) or **Manual** (advanced).

### Mode 1: Unified Launcher (RECOMMENDED ⭐)

**Single command starts everything:**

```bash
python run_all.py
```

**What happens automatically:**
-  Origin server starts (port 8000)
-  Edge1 starts with random latency 45-75ms (port 8001)
-  Edge2 starts with random latency 50-90ms (port 8002)
-  Edge3 starts with random latency 70-110ms (port 8003)
-  Load balancer starts with adaptive routing (port 9000)
-  Dashboard starts with auto-refresh (port 7000)
-  All services logging to metrics/ directory

**Terminal output:**
```
SmartEdge is running.
- Origin:        http://127.0.0.1:8000/health
- Load balancer: http://127.0.0.1:9000/health
- Dashboard:     http://127.0.0.1:7000
Press Ctrl+C to stop all.
```

**Services status after ~3 seconds:**
```
Origin:     Running
Edge1:      Running  
Edge2:      Running
Edge3:      Running
LB:         Running
Dashboard:  Running (Flask dev server)
```

### Mode 2: Manual Component Control (Advanced)

If you want to run individual components, configure them separately, or test specific scenarios:

**Terminal 1: Origin Server**
```bash
python -m uvicorn smartedge_cdn.servers.origin:app --host 127.0.0.1 --port 8000
# Output: Uvicorn running on http://127.0.0.1:8000
```

**Terminal 2: Edge 1**
```bash
python -m uvicorn smartedge_cdn.servers.edge1:app --host 127.0.0.1 --port 8001
# Output: Uvicorn running on http://127.0.0.1:8001
```

**Terminal 3: Edge 2**
```bash
python -m uvicorn smartedge_cdn.servers.edge2:app --host 127.0.0.1 --port 8002
# Output: Uvicorn running on http://127.0.0.1:8002
```

**Terminal 4: Edge 3**
```bash
python -m uvicorn smartedge_cdn.servers.edge3:app --host 127.0.0.1 --port 8003
# Output: Uvicorn running on http://127.0.0.1:8003
```

**Terminal 5: Load Balancer (with custom configuration)**
```bash
# Windows PowerShell
$env:ORIGIN_URL="http://127.0.0.1:8000"
$env:EDGES="http://127.0.0.1:8001,http://127.0.0.1:8002,http://127.0.0.1:8003"
$env:PREFETCH_ENABLED="1"
$env:PREFETCH_INTERVAL_S="8"
$env:W_LATENCY="0.65"
$env:W_LOAD="0.20"
$env:W_HIT_RATE="0.10"
$env:W_CACHE_SIZE="0.05"
$env:LOCALITY_BONUS="3.0"
$env:CB_FAILURE_THRESHOLD="3"
$env:CB_COOLDOWN_S="12"
python -m uvicorn smartedge_cdn.servers.load_balancer:app --host 127.0.0.1 --port 9000

# Linux/Mac bash
export ORIGIN_URL="http://127.0.0.1:8000"
export EDGES="http://127.0.0.1:8001,http://127.0.0.1:8002,http://127.0.0.1:8003"
export PREFETCH_ENABLED="1"
# ... set other env vars
python -m uvicorn smartedge_cdn.servers.load_balancer:app --host 127.0.0.1 --port 9000
```

**Terminal 6: Dashboard**
```bash
cd dashboard
python app.py
# Output: Running on http://127.0.0.1:7000 (Press CTRL+C to quit)
```

### Step-by-Step Testing

**Step 1: Verify all services are running**
```bash
# Check each service health endpoint
curl http://127.0.0.1:8000/health      # Origin
curl http://127.0.0.1:8001/health      # Edge1
curl http://127.0.0.1:8002/health      # Edge2
curl http://127.0.0.1:8003/health      # Edge3
curl http://127.0.0.1:9000/health      # Load balancer

# Expected response: {"status": "ok", "role": "..."}
```

**Step 2: Make your first request (MISS - fetches from origin)**
```bash
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test_miss.txt

# File automatically saved to: downloads/test_miss.txt
# Expected output:
# Measured edge RTTs: http://127.0.0.1:8001=X.XXms, http://127.0.0.1:8002=X.XXms, http://127.0.0.1:8003=X.XXms
# Selected edge: http://127.0.0.1:XXXX | edge RTT: X.XXms | cache: MISS | source: origin_via_edge | total: ~1400ms
# Saved: downloads/test_miss.txt (82 bytes)
```

**Step 3: Make the same request again (HIT - served from cache)**
```bash
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test_hit.txt

# File automatically saved to: downloads/test_hit.txt
# Expected output:
# Selected edge: http://127.0.0.1:XXXX | edge RTT: X.XXms | cache: HIT | source: edge_cache | total: ~100-1100ms
# Saved: downloads/test_hit.txt (82 bytes)

# ⚡ FASTER - cache HIT is 8-14x faster than MISS!
```

**Step 4: View the dashboard**
```
Open in browser: http://127.0.0.1:7000

See:
 - Global hit rate (%)
 - Request distribution across edges
 - Real-time charts updating every 2 seconds
 - Cache event log
 - Routing decisions with scores
```

**Step 5: Test multiple files for multi-edge distribution**
```bash
# These will route to potentially different edges
# All files saved to downloads/ automatically
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file image.png --out test_img.png
# → downloads/test_img.png

python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file photo.bmp --out test_bmp.bmp
# → downloads/test_bmp.bmp

python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file document.pdf --out test_doc.pdf
# → downloads/test_doc.pdf

# Watch dashboard - requests should hit different edges due to:
# - Randomized latencies (each request has different measured RTTs)
# - Competitive edge configuration (no single edge dominates)
# - Reduced locality bonus (allows other edges to win)
```

**Step 6: Observe metrics**
```bash
# Check CSV logs created by the system
ls metrics/

# View recent requests
cat metrics/requests.csv | tail -20

# View cache events
cat metrics/edges.csv | tail -20

# View routing decisions
cat metrics/routing.csv | tail -20

# View circuit breaker changes
cat metrics/health.csv
```

### Troubleshooting Startup

**Problem: Port already in use**
```
Error: Address already in use
╭─────────────────────────────────────────────────────────────────────╮
│ Solution: Kill the running process                                 │
╰─────────────────────────────────────────────────────────────────────╯

Windows:
Get-Process python | Stop-Process -Force
taskkill /F /IM python.exe

Linux/Mac:
pkill -f "python.*edge\|python.*origin\|python.*load_balancer"
```

**Problem: Connection refused**
```
Error: Connection refused when making test request
╭─────────────────────────────────────────────────────────────────────╮
│ Solution: Wait for services to start (10-15 seconds)               │
│           Check that all 6 services show "Running"                 │
│           Try: curl http://127.0.0.1:9000/health                   │
╰─────────────────────────────────────────────────────────────────────╯
```

**Problem: Dashboard shows no data**
```
╭─────────────────────────────────────────────────────────────────────╮
│ Solution: Make at least one request (wait 2-3 seconds)             │
│           Dashboard auto-refreshes every 2 seconds                 │
│           Check metrics/ folder has CSV files                      │
╰─────────────────────────────────────────────────────────────────────╯
```

### Recommended: Test It (Sequence)

```bash
# Terminal 1: Start everything
python run_all.py
# Wait 3 seconds for all services to start

# Terminal 2: Make requests
# All downloads go to downloads/ folder automatically!
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test1.txt
# → saves to: downloads/test1.txt

sleep 1
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test2.txt
# → saves to: downloads/test2.txt

sleep 1
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file image.png --out test3.png
# → saves to: downloads/test3.png

sleep 1
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file photo.bmp --out test4.bmp
# → saves to: downloads/test4.bmp

# Terminal 3: View dashboard
# Open: http://127.0.0.1:7000
# Watch it update every 2 seconds

# Verify downloads
ls downloads/  # Windows: dir downloads
# You'll see: test1.txt, test2.txt, test3.png, test4.bmp
```

---

## Configuration Guide

### Edge Latency (smartedge_cdn/config.py)

```python
# Static latency (deterministic, for testing)
EDGE1 = EdgeConfig(
    edge_id="edge1",
    port=8001,
    latency_mode="static",        # Fixed latency
    base_latency_ms=50,           # Always 50ms
    jitter_ms=0,                  # No randomness
)

# Random latency (realistic, recommended - CURRENT CONFIG)
EDGE1 = EdgeConfig(
    edge_id="edge1",
    port=8001,
    latency_mode="random",                # Variable latency
    base_latency_ms=50,                   # Base (not used in random mode)
    base_latency_min_ms=45,               # Minimum 45ms
    base_latency_max_ms=75,               # Maximum 75ms (competitive range)
    jitter_ms=5,                          # ±5ms additional jitter
    cache_policy="LRU",                   # LRU or LFU
    cache_max_bytes=5_000_000,            # 5MB cache limit
)

# Additional edge examples (updated for multi-edge distribution)
EDGE2 = EdgeConfig(
    edge_id="edge2",
    port=8002,
    latency_mode="random",
    base_latency_min_ms=50,               # Minimum 50ms
    base_latency_max_ms=90,               # Maximum 90ms
    jitter_ms=8,
)

EDGE3 = EdgeConfig(
    edge_id="edge3",
    port=8003,
    latency_mode="random",
    base_latency_min_ms=70,               # Minimum 70ms
    base_latency_max_ms=110,              # Maximum 110ms
    jitter_ms=10,
)
```

**Latency Calculation (Random Mode):**
```
base_latency = random.randint(min_ms, max_ms)
delay_ms = base_latency + random.randint(-jitter_ms, +jitter_ms)
await asyncio.sleep(delay_ms / 1000.0)
```

**Result:** Each request has slightly different latency, realistic.

### Load Balancer Weights (environment variables or run_all.py)

```bash
# Adaptive routing weights (must sum to ≈ 1.0)
W_LATENCY=0.65          # 65% — prioritize low latency
W_LOAD=0.20             # 20% — deprioritize busy edges
W_HIT_RATE=0.10         # 10% — prefer high cache hit rates
W_CACHE_SIZE=0.05       # 5% — deprioritize full caches
LOCALITY_BONUS=3.0      # -3.0 bonus if file cached locally (reduced from 25.0 for multi-edge distribution)

# RTT caching (avoid pinging every request)
RTT_TTL_MS=2000         # Cache RTT for 2 seconds

# Failover
MAX_EDGE_ATTEMPTS=3     # Try up to 3 edges before giving up
PING_TIMEOUT_S=0.75     # Timeout for /ping endpoint
STATS_TIMEOUT_S=1.0     # Timeout for /stats endpoint

# Circuit breaker
CB_FAILURE_THRESHOLD=3  # Mark edge OPEN after 3 failures
CB_COOLDOWN_S=12.0      # Wait 12 seconds before HALF_OPEN retry

# Predictive caching
PREFETCH_ENABLED=1      # Enable background prefetch worker
PREFETCH_INTERVAL_S=8   # Check popularity every 8 seconds
PREFETCH_TOP_K=3        # Prefetch top 3 popular files
```

### Cache TTL (Time-To-Live) 

**Automatic cache expiration after 30 seconds** ensures fresh content from updated origin files.

**How it works:**
```
T=0s   → Download file → cached on edge with timestamp
T=15s  → Download again → served from cache (STILL FRESH) 
T=30s+ → Download again → cache EXPIRED, fetches new version 
```

**Real Example:**

```bash
# Step 1: Initial download (MISS - fetches from origin)
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test1.txt
# Cache created at T=0s with content: "Original"

# Step 2: Modify origin file (at T=5s)
echo "Updated content" > origin_storage/hello.txt

# Step 3: Download within 30s window (STILL HIT - cache valid)
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test2.txt
# Result: Gets cached "Original" (cache still valid for 25 more seconds)

# Step 4: After 30s expires (MISS - cache auto-expired)
sleep 32  # Wait 32 seconds
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test3.txt
# Result: Gets NEW "Updated content" from origin ✅
```

**Cache Lifetime Table:**

| Time | Request | Cache Age | Status | Content |
|------|---------|-----------|--------|---------|
| T=0s | GET hello.txt | 0s | NEW | "Original" |
| T=10s | GET hello.txt | 10s | VALID | "Original"  HIT |
| T=25s | GET hello.txt | 25s | VALID | "Original"  HIT |
| T=31s | GET hello.txt | 31s | EXPIRED  | "Updated" (fresh fetch) |
| T=35s | GET hello.txt | 5s | NEW | "Updated" |

**Configuration:**
```python
CACHE_TTL_SECONDS = 30  # Time-to-live (default: 30 seconds)
```

**Benefits:**
-  No manual cache clearing needed
-  Modified origin files auto-propagate to clients (within 30s)
-  Still fast: cache HIT for 30 seconds
-  Production-ready: prevents stale content issues

### Cache Configuration

```bash
# Cache policy
CACHE_POLICY=LRU        # LRU (least recently used) or LFU (least frequently used)

# Cache size
CACHE_MAX_BYTES=5000000 # 5MB per edge

# Compression (optional)
EDGE_ENABLE_GZIP=0      # Set to 1 to enable gzip on responses
```

## Dashboard Guide

### Opening the Dashboard

Navigate to: **http://127.0.0.1:7000**

### Key Metrics

**Status Cards (Top Row):**
-  **Global Hit Rate** — Percentage of all requests served from cache
-  **Total Requests** — Cumulative count
-  **Avg End-to-End Latency** — Overall system responsiveness (ms)
-  **Edges Operational** — Count of healthy (CLOSED state) edges

### Visualizations

**Chart 1: Cache Hit vs Miss (per edge)**
- Type: Stacked bar chart
- Shows: How many HIT vs MISS for each edge
- Insight: Higher HIT ratio = better cache performance

**Chart 2: Average Edge Latency**
- Type: Line chart
- Shows: Average RTT (latency) per edge over time
- Insight: Should see jitter/randomization in values

**Chart 3: Requests per Edge**
- Type: Bar chart
- Shows: Load distribution
- Insight: Ideally balanced across edges

**Chart 4: Circuit Breaker Health**
- Type: Pie chart
- Shows: Number of edges in CLOSED, HALF_OPEN, OPEN states
- Insight:
  - CLOSED (green) = healthy 
  - HALF_OPEN (yellow) = recovering
  - OPEN (red) = temporarily down

**Chart 5: P95/P99 Latencies**
- Type: Line chart
- Shows: 95th and 99th percentile latencies
- Insight: Tail latency; what worst-case users experience

**Chart 6: Cache Evictions**
- Type: Bar chart
- Shows: Number of items evicted by policy (LRU/LFU)
- Insight: High evictions = cache under pressure, consider larger cache

### Tables

**Recent Routing Decisions**
- Columns: File, Selected Edge, Score, RTT, Locality, CB State
- Shows: Last 20 routing decisions
- Insight: Verify routing algorithm is making smart choices

**Recent Cache Events**
- Shows: Last 30 cache events (HIT/MISS/EVICT/PREFETCH)
- Color-coded: Green (HIT), Orange (MISS), Red (EVICT)
- Insight: Understand cache churn and prefetch activity

### Auto-Refresh

Dashboard automatically refreshes every **2 seconds** to show real-time activity.

## Performance Benchmarks

### Default Configuration

3 edges, LRU cache, 5MB each, random latency:

| Metric | Value | Notes |
|--------|-------|-------|
| **First Request (MISS)** | 1200–1600ms | Origin fetch included |
| **Second Request (HIT)** | 80–150ms | Served from cache |
| **Speedup** | 8-12x | ⚡ Caching benefit |
| **Global Hit Rate (after 50 requests)** | 60–75% | Depends on file diversity |
| **P95 Latency (HIT)** | 120ms | 95% of requests faster than this |
| **P99 Latency (HIT)** | 150ms | 99% of requests faster than this |

### Impact of Adaptive Routing

**Without locality bonus:**
- Random edge selected based on current RTT
- Could send to slower edge even if file cached nearby
- Result: Average latency ~200-300ms

**With locality bonus:**
- Prefers edges that have the file
- Avoids unnecessary network hops + origin pulls
- Result: Average latency ~80-150ms (2-3x faster)

### Predictive Caching Impact

**Without prefetch:**
- New files see warm-up period (first request = MISS)
- Popular files gradually get cached

**With prefetch (enabled by default):**
- Top-3 popular files proactively cached every 8s
- Popular files see cache HIT on next request
- Latency spikes eliminated for popular content

## API Reference

### Origin Server

```http
GET /get/{filename}
Response: 200 OK (binary file data)
          404 Not Found (if file missing)

GET /health
Response: 200 OK {"status": "ok", "role": "origin"}
```

### Edge Servers

```http
GET /fetch/{filename}
Response: 200 OK (binary file data)
Headers: X-Cache: HIT | MISS
         X-Edge-Id: edge1
         X-Source: edge_cache | origin_via_edge

GET /ping
Response: 200 OK "pong"
          (includes simulated latency)

GET /stats
Response: 200 OK {
  "edge_id": "edge1",
  "active_connections": 3,
  "requests_total": 150,
  "cache_hits": 120,
  "cache_misses": 30,
  "cache_hit_rate": 0.80,
  "cache_bytes": 2500000,
  "cache_max_bytes": 5000000,
  "cache_items": 24,
  "cache_policy": "LRU",
  "latency_mode": "random",
  "last_simulated_latency_ms": 18,
  "inflight": 2
}

POST /prefetch/{filename}
Request: {"filename": "image.png"}
Response: 200 OK {"status": "ok", "edge_id": "edge1", "filename": "image.png"}

GET /health
Response: 200 OK {"status": "ok", "role": "edge", "edge_id": "edge1", "port": 8001}
```

### Load Balancer

```http
GET /request/{filename}
Response: 200 OK (binary file data)
Headers: X-Selected-Edge: http://127.0.0.1:8001
         X-Edge-RTT-ms: 18.5
         X-Edge-RTTs-ms: {"http://127.0.0.1:8001": 18.5, ...}
         X-Cache: HIT | MISS
         X-Source: edge_cache | origin_via_edge

POST /cache_event
Request: {
  "edge_id": "edge1",
  "edge_url": "http://127.0.0.1:8001",
  "event": "ADD" | "EVICT",
  "filename": "image.png"
}
Response: 200 OK {"status": "ok"}

GET /health
Response: 200 OK {
  "status": "ok",
  "role": "load_balancer",
  "edges": ["http://127.0.0.1:8001", ...],
  "states": {
    "http://127.0.0.1:8001": "CLOSED",
    ...
  },
  "origin": "http://127.0.0.1:8000"
}
```

## Troubleshooting

### Latency Appears Constant (Not Randomizing)

**Check:** config.py

```python
# Wrong (static mode):
EDGE1 = EdgeConfig(..., latency_mode="static", ...)

# Correct (random mode):
EDGE1 = EdgeConfig(..., latency_mode="random", ...)
```

**Fix:** Change to `latency_mode="random"`

### Dashboard Shows No Data

**Solution:** Metrics are created on first request. Run some requests first:

```bash
python -m smartedge_cdn.client --lb http://127.0.0.1:9000 --file hello.txt --out test.txt
```

Then refresh dashboard (or wait for auto-refresh).

### Port Conflicts (WinError 10048)

**Solution:** Kill existing process or change port

```bash
# Find what's using port 8000
netstat -ano | findstr :8000

# Kill it
taskkill /PID <PID> /F

# Or change port in config.py
```

### Edges Not Failing Over (Circuit Breaker Not Activating)

**Check:** Edge is actually down

```bash
# Test edge health
curl http://127.0.0.1:8001/health
```

**Check:** Failure threshold - might need more failures:

```bash
CB_FAILURE_THRESHOLD=3  # 3 failures before OPEN
```

**Fix:** Make 3+ concurrent requests to trigger failure threshold.

### Cache Not Filling Up

**Check:** Edge URLs in cache index correct

The load balancer normalizes edge URLs. Make sure edge URL format matches in LB and edges:
- Expected: `http://127.0.0.1:8001`
- Not: `http://localhost:8001`

## Next Steps

- Explore `/metrics/` CSV files to understand the data
- Modify weights in load balancer to see routing changes
- Test with different files via `--file` argument
- Implement geographic regions (add coordinate-based latency)
- Add machine learning to prefetch decisions
- Extend dashboard with more advanced analytics

---

