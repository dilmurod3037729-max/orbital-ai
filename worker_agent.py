import os
import json
import subprocess
import time
import sys
import socket
import platform
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [WorkerAgent] %(levelname)s: %(message)s")
logger = logging.getLogger("worker_agent")

# Store config in AppData to avoid permission issues in Program Files
APPDATA = os.getenv("APPDATA") or os.path.expanduser("~")
CONFIG_DIR = os.path.join(APPDATA, "Orbital")
os.makedirs(CONFIG_DIR, exist_ok=True)
CONFIG_FILE = os.path.join(CONFIG_DIR, "worker_config.json")


def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def check_wsl():
    try:
        subprocess.check_call(
            ["wsl", "--status"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def check_dependencies():
    """Checks if Ray and vLLM are installed inside WSL."""
    print("Checking AI Environment status in WSL...")
    try:
        subprocess.check_call(
            ["wsl", "bash", "-c", "python3 -c 'import ray; import vllm'"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except subprocess.CalledProcessError:
        return False


def install_environment():
    """Installs necessary dependencies inside WSL."""
    print("\n>>> INITIALIZING AI ENVIRONMENT (First Run Only) <<<")
    print("This will auto-install Ray, vLLM, and Python inside WSL.")
    print("Please ensure you are connected to the Internet.")
    print("-----------------------------------------------------")

    install_cmds = [
        ("Updating System Lists...", "wsl -u root bash -c 'apt update'"),
        ("Installing Python & Pip...", "wsl -u root bash -c 'apt install -y python3 python3-pip'"),
        (
            "Installing Ray & vLLM (This may take a few minutes)...",
            "wsl bash -c 'pip install ray[serve] vllm streamlit fastapi uvicorn requests'",
        ),
    ]

    for desc, cmd in install_cmds:
        print(f"\n> {desc}")
        try:
            subprocess.check_call(cmd, shell=True)
        except subprocess.CalledProcessError:
            print(f"Error during installation step: {desc}")
            print("Please fix your internet connection or WSL installation.")
            input("Press Enter to exit...")
            sys.exit(1)

    print("\n>>> ENVIRONMENT SETUP COMPLETE! <<<")
    print("Proceeding to connection...\n")


def get_gpu_info():
    """Query GPU info from WSL via nvidia-smi."""
    try:
        result = subprocess.run(
            [
                "wsl",
                "bash",
                "-c",
                "nvidia-smi --query-gpu=name,memory.total,memory.free,memory.used --format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0 and result.stdout.strip():
            gpus = []
            for line in result.stdout.strip().split("\n"):
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 4:
                    gpus.append({
                        "name": parts[0],
                        "vram_total_mb": int(float(parts[1])),
                        "vram_free_mb": int(float(parts[2])),
                        "vram_used_mb": int(float(parts[3])),
                    })
            return gpus
    except Exception as e:
        print(f"Warning: Could not query GPU info: {e}")
    return []


def get_local_ip():
    """Get local LAN IP address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "unknown"


def get_master_ip():
    config = load_config()
    ip = config.get("master_ip")
    token = config.get("cluster_token", "")

    # Try auto-discovery first
    if not ip:
        print("\n>>> AUTO-DISCOVERY <<<")
        print("Tarmoqda Admin qidirilmoqda...")
        try:
            from discovery_service import DiscoveryClient
            client = DiscoveryClient(timeout=3.0, retries=3)
            result = client.discover()
            if result:
                ip = result.get("admin_ip", "")
                token = result.get("cluster_token", "")
                print(f"Admin topildi: {ip}")
                config["master_ip"] = ip
                config["cluster_token"] = token
                save_config(config)
                return ip, token
            else:
                print("Auto-discovery: Admin topilmadi")
        except ImportError:
            print("Auto-discovery moduli mavjud emas")
        except Exception as e:
            print(f"Auto-discovery xatosi: {e}")

    if not ip:
        print("\n>>> CLUSTER CONFIGURATION <<<")
        while not ip:
            ip = input("Enter Master Node IP Address (e.g., 192.168.1.50): ").strip()
        if not token:
            token = input("Enter Cluster Token (optional): ").strip()
        config["master_ip"] = ip
        config["cluster_token"] = token
        save_config(config)
        print(f"Saved Master IP: {ip}")
    else:
        print(f"Loaded Master IP from config: {ip}")
        new_ip = input(f"Press Enter to use {ip}, or type a new IP: ").strip()
        if new_ip:
            ip = new_ip
            config["master_ip"] = ip
            save_config(config)
            print(f"Updated Master IP to: {ip}")

    return ip, token


def report_to_master(master_ip, gpu_info, token=""):
    """Report this worker's GPU info to the master node."""
    try:
        import requests

        worker_info = {
            "hostname": platform.node(),
            "ip": get_local_ip(),
            "gpus": gpu_info,
            "total_vram_mb": sum(g["vram_total_mb"] for g in gpu_info),
            "token": token,
        }
        resp = requests.post(
            f"http://{master_ip}:8501/api/worker_report",
            json=worker_info,
            timeout=5,
        )
        if resp.status_code == 403:
            print(f"\u26d4 Token rad etildi! To'g'ri cluster token ni kiriting.")
            return False
        print(f"\u2714 Reported GPU info to master: {len(gpu_info)} GPU(s), {worker_info['total_vram_mb']}MB VRAM")
        return True
    except Exception as e:
        print(f"Note: Could not report to master dashboard: {e}")
        return True  # Don't block on report failure


def start_worker(master_ip, gpu_info, token=""):
    """Connect to Ray cluster with VRAM resource labels."""
    print(f"Connecting to Cluster Master at: {master_ip}")

    # Build custom resources string for VRAM reporting
    total_vram_mb = sum(g["vram_total_mb"] for g in gpu_info) if gpu_info else 0
    resources_arg = ""
    if total_vram_mb > 0:
        resources_arg = f" --resources='{{\"GPU_VRAM_MB\": {total_vram_mb}}}'"

    cmd = f"wsl bash -c 'ray stop; ray start --address={master_ip}:6379{resources_arg} --block'"

    while True:
        try:
            print(">>> Starting Ray Service...")
            # Report GPU info to master with token
            report_to_master(master_ip, gpu_info, token)

            process = subprocess.Popen(cmd, shell=True)

            # Start heartbeat thread
            import threading
            stop_event = threading.Event()
            def heartbeat():
                while not stop_event.is_set():
                    report_to_master(master_ip, gpu_info, token)
                    for _ in range(15):  # 15 second interval
                        if stop_event.is_set():
                            return
                        time.sleep(1)
            hb_thread = threading.Thread(target=heartbeat, daemon=True)
            hb_thread.start()

            process.wait()
            stop_event.set()

            print("Ray Worker stopped/disconnected. Reconnecting in 5 seconds...")
            time.sleep(5)
        except KeyboardInterrupt:
            print("\nStopping Worker Agent...")
            stop_event.set()
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(5)


if __name__ == "__main__":
    print("=========================================")
    print("   ORBITAL AI - SMART WORKER AGENT")
    print("=========================================")

    # 1. WSL Check
    if not check_wsl():
        print("CRITICAL ERROR: WSL2 is not installed!")
        print("Please run 'wsl --install' in PowerShell Administrator and restart.")
        input("Press Enter to exit...")
        sys.exit(1)

    # 2. Dependency Auto-Installation
    if not check_dependencies():
        print("Dependencies missing. Starting Auto-Setup...")
        install_environment()
    else:
        print("✔ Environment is valid.")

    # 3. Detect GPU
    print("\nDetecting GPU hardware...")
    gpu_info = get_gpu_info()
    if gpu_info:
        for i, gpu in enumerate(gpu_info):
            print(f"  GPU {i}: {gpu['name']} — {gpu['vram_total_mb']}MB VRAM")
    else:
        print("  Warning: No GPU detected via nvidia-smi")

    # 4. Connect
    current_ip, current_token = get_master_ip()
    start_worker(current_ip, gpu_info, current_token)
