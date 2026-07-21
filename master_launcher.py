import subprocess
import time
import webbrowser
import os
import sys
import threading

def run_ray_head():
    print("[1/3] Starting Ray Head Node...")
    # Ray Head
    cmd = "wsl bash -c 'ray stop; ray start --head --port=6379 --dashboard-host=0.0.0.0 --disable-usage-stats --block'"
    return subprocess.Popen(cmd, shell=True)

def run_orchestrator():
    print("[2/3] Starting Orchestrator...")
    # Orchestrator
    # We assume 'cluster_orchestrator.py' is in the same directory or accessible via WSL path
    # For robust packaging, we might need to copy it to WSL or run from current mounted path.
    # Assuming runtime is in current Windows directory, which WSL mounts at /mnt/c/...
    
    # Get current directory in WSL format
    cwd = os.getcwd()
    drive = cwd[0].lower()
    path = cwd[2:].replace("\\", "/")
    wsl_path = f"/mnt/{drive}{path}"
    
    cmd = f"wsl bash -c 'cd \"{wsl_path}\" && serve run cluster_orchestrator:deployment'"
    return subprocess.Popen(cmd, shell=True)

def run_dashboard():
    print("[3/3] Starting Dashboard...")
    
    cwd = os.getcwd()
    drive = cwd[0].lower()
    path = cwd[2:].replace("\\", "/")
    wsl_path = f"/mnt/{drive}{path}"

    cmd = f"wsl bash -c 'cd \"{wsl_path}\" && python3 web_dashboard.py'"
    return subprocess.Popen(cmd, shell=True)

if __name__ == "__main__":
    print("=========================================")
    print("   AI CLUSTER MASTER CONTROL")
    print("=========================================")
    
    try:
        p_ray = run_ray_head()
        time.sleep(5) # Wait for Ray to init
        
        p_orch = run_orchestrator()
        time.sleep(2)
        
        p_dash = run_dashboard()
        
        print("\nAll Services Started!")
        print("Dashboard available at: http://localhost:8501")
        webbrowser.open("http://localhost:8501")
        
        print("\n[INFO] Keep this window open.")
        print("Press Ctrl+C to STOP all services.")
        
        p_ray.wait()
        
    except KeyboardInterrupt:
        print("\nStopping services...")
        # Try to kill gently
        subprocess.run("wsl bash -c 'ray stop'", shell=True)
        # Force kill python processes if needed
        if 'p_orch' in locals(): p_orch.terminate()
        if 'p_dash' in locals(): p_dash.terminate()
        
    print("Goodbye.")
