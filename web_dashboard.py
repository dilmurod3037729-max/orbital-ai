"""
Orbital AI — Web Dashboard Server
Serves the premium HTML dashboard and proxies API calls to the orchestrator.
"""
import asyncio
import json
import os
import subprocess
import platform
import socket
import time
from pathlib import Path
from typing import Dict, List

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import httpx

from auth_manager import AuthManager

# ─── Configuration ───────────────────────────────────────────────────────────

ORCHESTRATOR_URL = "http://127.0.0.1:8002"
DASHBOARD_PORT = 8501
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="Orbital AI Dashboard")
auth = AuthManager()

# Store worker reports from worker_agent.py
worker_reports: Dict[str, dict] = {}

# WebSocket connections for live updates
ws_clients: List[WebSocket] = []

# Heartbeat timeout (seconds) — workers not seen for this long are marked offline
WORKER_TIMEOUT = 30

# ─── Local GPU Detection (Master PC) ────────────────────────────────────────

_local_gpu_cache = None

def detect_local_gpu():
    """Detect GPU on this (master) machine via nvidia-smi."""
    global _local_gpu_cache
    if _local_gpu_cache is not None:
        return _local_gpu_cache

    gpus = []
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.free,memory.used", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0 and result.stdout.strip():
            for line in result.stdout.strip().split("\n"):
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 4:
                    gpus.append({
                        "name": parts[0],
                        "vram_total_mb": int(float(parts[1])),
                        "vram_free_mb": int(float(parts[2])),
                        "vram_used_mb": int(float(parts[3])),
                    })
    except Exception:
        pass

    _local_gpu_cache = gpus
    return gpus


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ─── Model Catalog (imported from native_orchestrator — single source of truth) ─
try:
    from native_orchestrator import MODEL_CATALOG as FALLBACK_CATALOG
except ImportError:
    FALLBACK_CATALOG = {
        "TinyLlama/TinyLlama-1.1B-Chat-v1.0": {
            "vram_gb": 2, "params": "1.1B",
            "description": "TinyLlama — fast chat, low-end GPUs",
            "category": "nano",
        },
    }


def build_local_recommendations():
    """Build recommendations from local GPU info when orchestrator is offline."""
    gpus = detect_local_gpu()
    total_vram_mb = sum(g["vram_total_mb"] for g in gpus) if gpus else 0
    total_vram_gb = round(total_vram_mb / 1024, 1) if total_vram_mb else 0

    recommendations = []
    for model_id, info in FALLBACK_CATALOG.items():
        required = info["vram_gb"]
        headroom = total_vram_gb * 0.9

        if headroom > 0 and required <= headroom * 0.7:
            fit = "perfect"
            fit_icon = "✅"
        elif headroom > 0 and required <= headroom:
            fit = "tight"
            fit_icon = "⚠️"
        else:
            fit = "too_large"
            fit_icon = "❌"

        recommendations.append({
            "model_id": model_id,
            "params": info["params"],
            "vram_required_gb": required,
            "description": info["description"],
            "category": info["category"],
            "fit": fit,
            "fit_icon": fit_icon,
        })

    order = {"perfect": 0, "tight": 1, "too_large": 2}
    recommendations.sort(key=lambda m: (order[m["fit"]], m["vram_required_gb"]))

    return {
        "total_vram_gb": total_vram_gb,
        "vram_source": "local (master PC)",
        "total_gpus": len(gpus),
        "models": recommendations,
    }


def build_local_nodes():
    """Build node info from local GPU when orchestrator is offline."""
    gpus = detect_local_gpu()
    if not gpus:
        return {"nodes": [], "worker_reports": list(worker_reports.values())}

    total_vram = sum(g["vram_total_mb"] for g in gpus)
    return {
        "nodes": [{
            "node_id": "master",
            "hostname": platform.node(),
            "ip": get_local_ip(),
            "alive": True,
            "gpu_count": len(gpus),
            "gpu_details": gpus,
            "gpu_vram_mb": total_vram,
            "gpu_vram_gb": round(total_vram / 1024, 1),
            "is_master": True,
        }],
        "worker_reports": list(worker_reports.values()),
    }



# ─── Static File Serving ─────────────────────────────────────────────────────

@app.get("/")
async def serve_dashboard():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ─── API Proxy Endpoints ─────────────────────────────────────────────────────

async def _proxy_get(path: str):
    """Forward GET request to orchestrator."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{ORCHESTRATOR_URL}{path}")
            return JSONResponse(content=resp.json(), status_code=resp.status_code)
    except httpx.ConnectError:
        return JSONResponse(
            content={"error": "Cannot connect to Orchestrator. Is 'start_head.bat' running?"},
            status_code=503,
        )
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


async def _proxy_post(path: str, data: dict = None, params: dict = None):
    """Forward POST request to orchestrator."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(f"{ORCHESTRATOR_URL}{path}", json=data, params=params)
            return JSONResponse(content=resp.json(), status_code=resp.status_code)
    except httpx.ConnectError:
        return JSONResponse(
            content={"error": "Cannot connect to Orchestrator."},
            status_code=503,
        )
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.get("/api/status")
async def api_status():
    return await _proxy_get("/status")


@app.get("/api/nodes")
async def api_nodes():
    result = await _proxy_get("/nodes")

    # Merge worker self-reports for extra GPU info
    if hasattr(result, "body"):
        try:
            body = json.loads(result.body)
            nodes = body.get("nodes", [])
            for node in nodes:
                ip = node.get("ip", "")
                if ip in worker_reports:
                    report = worker_reports[ip]
                    if report.get("gpus"):
                        node["gpu_details"] = report["gpus"]
                        if not node.get("gpu_vram_mb"):
                            node["gpu_vram_mb"] = report.get("total_vram_mb", 0)
                            node["gpu_vram_gb"] = round(node["gpu_vram_mb"] / 1024, 1)
            body["nodes"] = nodes
            body["worker_reports"] = list(worker_reports.values())
            return JSONResponse(content=body)
        except Exception:
            pass

    return result


@app.get("/api/recommendations")
async def api_recommendations():
    return await _proxy_get("/recommendations")


@app.get("/api/catalog")
async def api_catalog():
    return await _proxy_get("/catalog")


@app.post("/api/set_model")
async def api_set_model(data: dict):
    return await _proxy_post("/set_model", data=data)


@app.post("/api/generate")
async def api_generate(data: dict):
    return await _proxy_post("/generate", data=data)


# ─── Worker Self-Report Endpoint ─────────────────────────────────────────────

@app.post("/api/worker_report")
async def worker_report(data: dict):
    """Receive GPU info directly from worker_agent.py with optional token validation."""
    # Token validation (if cluster has a token set)
    worker_token = data.get("token", "")
    cluster_token = auth.get_cluster_token()
    if cluster_token and worker_token != cluster_token:
        return JSONResponse(
            content={"error": "Invalid cluster token. Access denied."},
            status_code=403,
        )

    ip = data.get("ip", "unknown")
    data["last_seen"] = time.time()
    data["status"] = "online"
    worker_reports[ip] = data
    # Broadcast to WebSocket clients
    await broadcast({"type": "worker_update", "data": data})
    return {"status": "ok"}


@app.get("/api/workers")
async def api_workers():
    """Get all workers with online/offline status based on heartbeat."""
    now = time.time()
    workers = []
    for ip, report in worker_reports.items():
        last_seen = report.get("last_seen", 0)
        is_online = (now - last_seen) < WORKER_TIMEOUT
        workers.append({
            "ip": ip,
            "hostname": report.get("hostname", "unknown"),
            "gpus": report.get("gpus", []),
            "total_vram_mb": report.get("total_vram_mb", 0),
            "status": "online" if is_online else "offline",
            "last_seen": last_seen,
            "uptime": report.get("uptime", 0),
        })
    return {"workers": workers, "total": len(workers), "online": sum(1 for w in workers if w["status"] == "online")}


@app.get("/api/cluster_token")
async def api_cluster_token():
    """Get cluster token (admin only — shown in dashboard)."""
    return {"token": auth.get_cluster_token()}


# ─── WebSocket for Real-Time Updates ─────────────────────────────────────────

async def broadcast(message: dict):
    """Send message to all connected WebSocket clients."""
    dead = []
    for ws in ws_clients:
        try:
            await ws.send_json(message)
        except Exception:
            dead.append(ws)
    for ws in dead:
        ws_clients.remove(ws)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    ws_clients.append(ws)
    try:
        # Send initial state
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                status = (await client.get(f"{ORCHESTRATOR_URL}/status")).json()
                nodes = (await client.get(f"{ORCHESTRATOR_URL}/nodes")).json()
                recs = (await client.get(f"{ORCHESTRATOR_URL}/recommendations")).json()
                await ws.send_json({"type": "full_update", "status": status, "nodes": nodes, "recommendations": recs})
        except Exception:
            local_gpus = detect_local_gpu()
            local_gpu_count = len(local_gpus)
            await ws.send_json({"type": "full_update", "status": {"status": "Standalone", "total_gpus": local_gpu_count, "connected_nodes": 1 if local_gpu_count else 0, "model_name": "None", "tensor_parallel_size": 0}, "nodes": build_local_nodes(), "recommendations": build_local_recommendations()})

        # Periodic updates
        while True:
            try:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    status = (await client.get(f"{ORCHESTRATOR_URL}/status")).json()
                    nodes = (await client.get(f"{ORCHESTRATOR_URL}/nodes")).json()
                    recs = (await client.get(f"{ORCHESTRATOR_URL}/recommendations")).json()

                # Merge worker reports
                node_list = nodes.get("nodes", [])
                for node in node_list:
                    ip = node.get("ip", "")
                    if ip in worker_reports:
                        report = worker_reports[ip]
                        if report.get("gpus"):
                            node["gpu_details"] = report["gpus"]
                            if not node.get("gpu_vram_mb"):
                                node["gpu_vram_mb"] = report.get("total_vram_mb", 0)
                                node["gpu_vram_gb"] = round(node["gpu_vram_mb"] / 1024, 1)
                nodes["nodes"] = node_list
                nodes["worker_reports"] = list(worker_reports.values())

                await ws.send_json({"type": "full_update", "status": status, "nodes": nodes, "recommendations": recs})
            except httpx.ConnectError:
                local_gpus = detect_local_gpu()
                local_gpu_count = len(local_gpus)
                await ws.send_json({"type": "full_update", "status": {"status": "Standalone", "total_gpus": local_gpu_count, "connected_nodes": 1 if local_gpu_count else 0, "model_name": "None", "tensor_parallel_size": 0}, "nodes": build_local_nodes(), "recommendations": build_local_recommendations()})

            await asyncio.sleep(3)

    except WebSocketDisconnect:
        pass
    finally:
        if ws in ws_clients:
            ws_clients.remove(ws)


# ─── Entry Point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=========================================")
    print("   ORBITAL AI — DASHBOARD SERVER")
    print("=========================================")
    print(f"   Dashboard: http://localhost:{DASHBOARD_PORT}")
    print("=========================================")
    uvicorn.run(app, host="0.0.0.0", port=DASHBOARD_PORT, log_level="info")
