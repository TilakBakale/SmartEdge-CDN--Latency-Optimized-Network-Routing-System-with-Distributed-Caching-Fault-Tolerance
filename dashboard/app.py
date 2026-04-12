from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template_string


METRICS_DIR = Path(os.getenv("METRICS_DIR", "metrics"))
REQUESTS_CSV = METRICS_DIR / "requests.csv"
EDGES_CSV = METRICS_DIR / "edges.csv"
ROUTING_CSV = METRICS_DIR / "routing.csv"
HEALTH_CSV = METRICS_DIR / "health.csv"

app = Flask(__name__)


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@app.get("/api/metrics")
def api_metrics():
    req = _read_csv(REQUESTS_CSV)
    edge_events = _read_csv(EDGES_CSV)
    routing = _read_csv(ROUTING_CSV)
    health = _read_csv(HEALTH_CSV)

    # Process requests
    hit_miss = defaultdict(lambda: {"HIT": 0, "MISS": 0, "PREFETCH": 0})
    edge_req_count = Counter()
    edge_latency = defaultdict(list)
    total_latency = []
    hit_miss_global = {"HIT": 0, "MISS": 0, "PREFETCH": 0}
    
    for row in req:
        edge = row.get("selected_edge", "unknown")
        cache = row.get("cache_status", "-")
        edge_req_count[edge] += 1
        if cache in ("HIT", "MISS", "PREFETCH"):
            hit_miss[edge][cache] += 1
            hit_miss_global[cache] += 1
        try:
            edge_latency[edge].append(float(row.get("edge_rtt_ms", "0")))
            total_latency.append(float(row.get("total_ms", "0")))
        except ValueError:
            pass

    avg_latency = {k: (sum(v) / len(v) if v else 0.0) for k, v in edge_latency.items()}
    p95_latency = {k: (sorted(v)[int(len(v)*0.95)] if v else 0.0) for k, v in edge_latency.items()}
    p99_latency = {k: (sorted(v)[int(len(v)*0.99)] if v else 0.0) for k, v in edge_latency.items()}
    
    avg_total_latency = sum(total_latency) / len(total_latency) if total_latency else 0.0
    
    # Process edge events
    eviction_count = Counter()
    for row in edge_events:
        event = row.get("event", "")
        edge_id = row.get("edge_id", "")
        if event == "EVICT":
            eviction_count[edge_id] += 1

    # Process health
    last_health = {}
    for row in health[-100:]:
        edge = row.get("edge", "")
        if edge:
            last_health[edge] = {
                "state": row.get("state", ""),
                "failures": row.get("failures", "0"),
                "detail": row.get("detail", ""),
            }

    # Compute global hit rate
    total_requests = hit_miss_global["HIT"] + hit_miss_global["MISS"] + hit_miss_global["PREFETCH"]
    global_hit_rate = (hit_miss_global["HIT"] / total_requests * 100) if total_requests > 0 else 0.0

    return jsonify(
        {
            "hit_miss": {k: dict(v) for k, v in hit_miss.items()},
            "hit_miss_global": hit_miss_global,
            "global_hit_rate": round(global_hit_rate, 2),
            "avg_latency": {k: round(v, 2) for k, v in avg_latency.items()},
            "p95_latency": {k: round(v, 2) for k, v in p95_latency.items()},
            "p99_latency": {k: round(v, 2) for k, v in p99_latency.items()},
            "avg_total_latency": round(avg_total_latency, 2),
            "requests_per_edge": dict(edge_req_count),
            "evictions_per_edge": dict(eviction_count),
            "recent_routing": routing[-50:],
            "recent_requests": req[-50:],
            "edge_health": last_health,
            "edge_events": edge_events[-60:],
        }
    )


@app.get("/")
def dashboard():
    return render_template_string(
        """
<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>SmartEdge CDN Dashboard</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body { 
      font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
      background: linear-gradient(135deg, #0b1220 0%, #1a2540 100%);
      color: #e7edf7;
      padding: 20px;
    }
    .container { max-width: 1600px; margin: 0 auto; }
    h1 { 
      margin-bottom: 10px; 
      font-size: 32px;
      background: linear-gradient(135deg, #4dd0e1, #26c6da);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    .subtitle { color: #a8b8d8; margin-bottom: 20px; font-size: 14px; }
    .status-row { display: flex; gap: 15px; margin-bottom: 20px; flex-wrap: wrap; }
    .stat-card {
      background: linear-gradient(135deg, #1a2a4a, #0f1f3a);
      border: 1px solid #26324d;
      border-radius: 12px;
      padding: 16px;
      flex: 1;
      min-width: 200px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.3);
    }
    .stat-value { font-size: 28px; font-weight: bold; color: #4dd0e1; }
    .stat-label { font-size: 12px; color: #8fa3c3; margin-top: 4px; text-transform: uppercase; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(450px, 1fr)); gap: 16px; margin-bottom: 16px; }
    .card {
      background: linear-gradient(135deg, #121a2b, #0f1620);
      border: 1px solid #26324d;
      border-radius: 12px;
      padding: 16px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.3);
    }
    .card h3 { margin-bottom: 12px; font-size: 16px; color: #4dd0e1; }
    .card canvas { max-height: 300px; }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
      margin-top: 12px;
    }
    thead { background: rgba(77, 208, 225, 0.1); }
    th, td {
      border-bottom: 1px solid #23314e;
      padding: 8px;
      text-align: left;
    }
    tr:hover { background: rgba(77, 208, 225, 0.05); }
    .badge {
      display: inline-block;
      padding: 3px 8px;
      border-radius: 4px;
      font-size: 11px;
      font-weight: bold;
    }
    .badge-hit { background: rgba(76, 175, 80, 0.2); color: #4caf50; }
    .badge-miss { background: rgba(255, 152, 0, 0.2); color: #ff9800; }
    .badge-prefetch { background: rgba(103, 58, 183, 0.2); color: #673ab7; }
    .badge-closed { background: rgba(76, 175, 80, 0.2); color: #4caf50; }
    .badge-open { background: rgba(244, 67, 54, 0.2); color: #f44336; }
    .badge-half { background: rgba(255, 193, 7, 0.2); color: #ffc107; }
    .full-width { grid-column: 1 / -1; }
    .event-item {
      padding: 8px;
      border-bottom: 1px solid #23314e;
      font-size: 12px;
    }
    .event-item.HIT { border-left: 3px solid #4caf50; }
    .event-item.MISS { border-left: 3px solid #ff9800; }
    .event-item.EVICT { border-left: 3px solid #f44336; }
    .footer { text-align: center; margin-top: 30px; color: #6a7a9a; font-size: 12px; }
    .loading { color: #ffc107; font-style: italic; }
  </style>
</head>
<body>
  <div class="container">
    <h1>⚡ SmartEdge CDN Dashboard</h1>
    <div class="subtitle">Real-time monitoring • Auto-refresh: 2 seconds</div>
    
    <div class="status-row">
      <div class="stat-card">
        <div class="stat-value" id="globalHitRate">-</div>
        <div class="stat-label">Global Hit Rate</div>
      </div>
      <div class="stat-card">
        <div class="stat-value" id="totalRequests">-</div>
        <div class="stat-label">Total Requests</div>
      </div>
      <div class="stat-card">
        <div class="stat-value" id="avgTotalLatency">-</div>
        <div class="stat-label">Avg End-to-End Latency (ms)</div>
      </div>
      <div class="stat-card">
        <div class="stat-value" id="edgesUp">-</div>
        <div class="stat-label">Edges Operational</div>
      </div>
    </div>

    <div class="grid">
      <div class="card">
        <h3>📊 Cache Hit vs Miss (by edge)</h3>
        <canvas id="hitMiss"></canvas>
      </div>
      <div class="card">
        <h3>📈 Average Edge Latency (RTT ms)</h3>
        <canvas id="latency"></canvas>
      </div>
      <div class="card">
        <h3>📍 Requests per Edge</h3>
        <canvas id="reqCount"></canvas>
      </div>
      <div class="card">
        <h3>🔌 Circuit Breaker Health</h3>
        <canvas id="healthPie"></canvas>
      </div>
    </div>

    <div class="grid">
      <div class="card">
        <h3>📉 P95/P99 Edge Latency (ms)</h3>
        <canvas id="latencyPercentiles"></canvas>
      </div>
      <div class="card">
        <h3>🗑️ Cache Evictions per Edge</h3>
        <canvas id="evictions"></canvas>
      </div>
    </div>

    <div class="card full-width">
      <h3>🔀 Recent Routing Decisions</h3>
      <table id="routingTable">
        <thead>
          <tr>
            <th>File</th>
            <th>Selected Edge</th>
            <th>Routing Score</th>
            <th>Edge RTT (ms)</th>
            <th>Locality</th>
            <th>CB State</th>
          </tr>
        </thead>
        <tbody></tbody>
      </table>
    </div>

    <div class="card full-width">
      <h3>📋 Recent Cache Events</h3>
      <div id="eventsLog" style="max-height: 300px; overflow-y: auto;"></div>
    </div>

    <div class="footer">
      SmartEdge CDN © 2026 | Dashboard updating in real-time
    </div>
  </div>

<script>
let hitMissChart, latencyChart, reqCountChart, healthChart, latencyPercentilesChart, evictionsChart;

function createChartInstance(chartId, type, title) {
  const ctx = document.getElementById(chartId).getContext('2d');
  return new Chart(ctx, {
    type: type,
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: { legend: { labels: { color: '#a8b8d8' } } },
      scales: type !== 'pie' ? {
        x: { ticks: { color: '#a8b8d8' }, grid: { color: 'rgba(77, 208, 225, 0.1)' } },
        y: { ticks: { color: '#a8b8d8' }, grid: { color: 'rgba(77, 208, 225, 0.1)' } }
      } : {}
    },
    data: { labels: [], datasets: [] }
  });
}

async function loadData() {
  try {
    const res = await fetch('/api/metrics');
    const d = await res.json();
    
    const edges = Object.keys(d.requests_per_edge).sort();

    // Update stat cards
    document.getElementById('globalHitRate').textContent = d.global_hit_rate.toFixed(1) + '%';
    const totalReq = d.hit_miss_global.HIT + d.hit_miss_global.MISS + d.hit_miss_global.PREFETCH;
    document.getElementById('totalRequests').textContent = totalReq;
    document.getElementById('avgTotalLatency').textContent = d.avg_total_latency.toFixed(0);
    
    const edgesUp = Object.values(d.edge_health).filter(h => h.state === 'CLOSED').length;
    document.getElementById('edgesUp').textContent = edgesUp + ' / ' + Object.keys(d.edge_health).length;

    // Hit/Miss Chart
    const hitData = edges.map(e => (d.hit_miss[e]||{}).HIT || 0);
    const missData = edges.map(e => (d.hit_miss[e]||{}).MISS || 0);
    
    if (!hitMissChart) {
      hitMissChart = createChartInstance('hitMiss', 'bar', 'Hit vs Miss');
    }
    hitMissChart.data.labels = edges;
    hitMissChart.data.datasets = [
      { label: 'HIT', data: hitData, backgroundColor: 'rgba(76, 175, 80, 0.7)' },
      { label: 'MISS', data: missData, backgroundColor: 'rgba(255, 152, 0, 0.7)' }
    ];
    hitMissChart.update();

    // Latency Chart
    const avgLat = edges.map(e => (d.avg_latency[e] || 0).toFixed(1));
    if (!latencyChart) {
      latencyChart = createChartInstance('latency', 'line', 'Latency');
    }
    latencyChart.data.labels = edges;
    latencyChart.data.datasets = [
      { 
        label: 'Avg RTT (ms)', 
        data: avgLat,
        borderColor: '#4dd0e1',
        backgroundColor: 'rgba(77, 208, 225, 0.1)',
        fill: true,
        tension: 0.4,
        pointBackgroundColor: '#4dd0e1'
      }
    ];
    latencyChart.update();

    // Request Count Chart
    const reqCount = edges.map(e => d.requests_per_edge[e] || 0);
    if (!reqCountChart) {
      reqCountChart = createChartInstance('reqCount', 'bar', 'Requests');
    }
    reqCountChart.data.labels = edges;
    reqCountChart.data.datasets = [
      { label: 'Requests', data: reqCount, backgroundColor: 'rgba(156, 39, 176, 0.7)' }
    ];
    reqCountChart.update();

    // Health Pie Chart
    const healthStates = Object.values(d.edge_health).map(v => v.state || 'CLOSED');
    const openCount = healthStates.filter(s => s === 'OPEN').length;
    const halfCount = healthStates.filter(s => s === 'HALF_OPEN').length;
    const closedCount = healthStates.filter(s => s === 'CLOSED').length;
    
    if (!healthChart) {
      healthChart = createChartInstance('healthPie', 'pie', 'Health');
    }
    healthChart.data.labels = ['CLOSED (Healthy)', 'HALF_OPEN (Recovering)', 'OPEN (Down)'];
    healthChart.data.datasets = [
      {
        data: [closedCount, halfCount, openCount],
        backgroundColor: ['rgba(76, 175, 80, 0.7)', 'rgba(255, 193, 7, 0.7)', 'rgba(244, 67, 54, 0.7)']
      }
    ];
    healthChart.update();

    // P95/P99 Latencies
    const p95Lat = edges.map(e => (d.p95_latency[e] || 0).toFixed(1));
    const p99Lat = edges.map(e => (d.p99_latency[e] || 0).toFixed(1));
    if (!latencyPercentilesChart) {
      latencyPercentilesChart = createChartInstance('latencyPercentiles', 'line', 'Percentiles');
    }
    latencyPercentilesChart.data.labels = edges;
    latencyPercentilesChart.data.datasets = [
      { label: 'P95', data: p95Lat, borderColor: '#ff9800', tension: 0.4 },
      { label: 'P99', data: p99Lat, borderColor: '#f44336', tension: 0.4 }
    ];
    latencyPercentilesChart.update();

    // Evictions Chart
    const evictions = edges.map(e => d.evictions_per_edge[e] || 0);
    if (!evictionsChart) {
      evictionsChart = createChartInstance('evictions', 'bar', 'Evictions');
    }
    evictionsChart.data.labels = edges;
    evictionsChart.data.datasets = [
      { label: 'Evictions', data: evictions, backgroundColor: 'rgba(244, 67, 54, 0.7)' }
    ];
    evictionsChart.update();

    // Routing Table
    const tbody = document.querySelector('#routingTable tbody');
    tbody.innerHTML = '';
    (d.recent_routing || []).slice().reverse().slice(0, 20).forEach(r => {
      const tr = document.createElement('tr');
      const locality = r.cache_locality === '1' ? '✓ Yes' : '✗ No';
      tr.innerHTML = `
        <td>${r.filename || '-'}</td>
        <td>${r.selected_edge || '-'}</td>
        <td>${r.score || '-'}</td>
        <td>${r.latency_ms || '-'}</td>
        <td>${locality}</td>
        <td><span class="badge badge-${r.state?.toLowerCase() || 'closed'}">${r.state || 'CLOSED'}</span></td>
      `;
      tbody.appendChild(tr);
    });

    // Events Log
    const eventsDiv = document.getElementById('eventsLog');
    eventsDiv.innerHTML = '';
    (d.edge_events || []).slice().reverse().slice(0, 30).forEach(e => {
      const div = document.createElement('div');
      div.className = 'event-item ' + (e.event || '');
      const time = e.ts || new Date().toLocaleTimeString();
      div.textContent = `[${time}] ${e.edge_id || ''} - ${e.event || ''}: ${e.filename || ''} (${e.bytes || 0}B)`;
      eventsDiv.appendChild(div);
    });

  } catch (err) {
    console.error('Error loading metrics:', err);
  }
}

setInterval(loadData, 2000);
loadData();
</script>
</body>
</html>
        """
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=7000, debug=True)


