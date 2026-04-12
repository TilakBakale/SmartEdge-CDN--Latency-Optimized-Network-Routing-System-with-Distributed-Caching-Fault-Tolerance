from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
import re


ROOT = os.path.dirname(os.path.abspath(__file__))
PROJECT_PORTS = [7000, 8000, 8001, 8002, 8003, 9000]


def _popen(args: list[str], env: dict[str, str] | None = None) -> subprocess.Popen:
    e = os.environ.copy()
    if env:
        e.update(env)
    return subprocess.Popen(
        args,
        cwd=ROOT,
        env=e,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
    )


def _kill_pid_windows(pid: int) -> None:
    subprocess.run(["taskkill", "/PID", str(pid), "/F"], cwd=ROOT, capture_output=True, text=True)


def _free_project_ports() -> None:
    if os.name != "nt":
        return
    pid_set: set[int] = set()
    for port in PROJECT_PORTS:
        r = subprocess.run(
            ["netstat", "-ano"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        for line in r.stdout.splitlines():
            if f":{port}" in line and "LISTENING" in line:
                m = re.search(r"LISTENING\s+(\d+)\s*$", line)
                if m:
                    pid_set.add(int(m.group(1)))
    for pid in sorted(pid_set):
        _kill_pid_windows(pid)


def main() -> int:
    py = sys.executable or "python"

    procs: list[subprocess.Popen] = []
    try:
        _free_project_ports()

        # Origin
        procs.append(_popen([py, "-m", "uvicorn", "smartedge_cdn.servers.origin:app", "--host", "127.0.0.1", "--port", "8000"]))

        # Edges (code-based configs)
        procs.append(_popen([py, "-m", "uvicorn", "smartedge_cdn.servers.edge1:app", "--host", "127.0.0.1", "--port", "8001"]))
        procs.append(_popen([py, "-m", "uvicorn", "smartedge_cdn.servers.edge2:app", "--host", "127.0.0.1", "--port", "8002"]))
        procs.append(_popen([py, "-m", "uvicorn", "smartedge_cdn.servers.edge3:app", "--host", "127.0.0.1", "--port", "8003"]))

        # Load balancer (adaptive routing + prefetch + circuit breaker)
        lb_env = {
            "ORIGIN_URL": "http://127.0.0.1:8000",
            "EDGES": "http://127.0.0.1:8001,http://127.0.0.1:8002,http://127.0.0.1:8003",
            "PREFETCH_ENABLED": "1",
            "PING_TIMEOUT_S": "0.5",
            "STATS_TIMEOUT_S": "0.8",
        }
        procs.append(_popen([py, "-m", "uvicorn", "smartedge_cdn.servers.load_balancer:app", "--host", "127.0.0.1", "--port", "9000"], env=lb_env))

        # Dashboard
        procs.append(_popen([py, os.path.join("dashboard", "app.py")]))

        print("SmartEdge is running.")
        print("- Origin:        http://127.0.0.1:8000/health")
        print("- Load balancer: http://127.0.0.1:9000/health")
        print("- Dashboard:     http://127.0.0.1:7000")
        print("Press Ctrl+C to stop all.")

        while True:
            time.sleep(1)
            for p in procs:
                if p.poll() is not None:
                    raise RuntimeError(f"Process exited early: pid={p.pid} code={p.returncode}")
    except KeyboardInterrupt:
        pass
    finally:
        for p in reversed(procs):
            try:
                if os.name == "nt":
                    p.send_signal(signal.CTRL_BREAK_EVENT)
                    time.sleep(0.2)
                p.terminate()
            except Exception:
                pass
        for p in reversed(procs):
            try:
                p.wait(timeout=5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

