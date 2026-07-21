import subprocess
import os
import shutil
import sys

def check_pyinstaller():
    try:
        subprocess.check_call([sys.executable, "-m", "PyInstaller", "--version"])
    except:
        print("PyInstaller not found. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

def build_exe(script_name, exe_name, dist_folder):
    print(f"Building {exe_name} from {script_name}...")
    
    # --onefile: bundle everything into one exe
    # --name: name of the exe
    # --distpath: where to put it
    # --workpath: temp build files
    # --specpath: temp spec files
    # --clean: clean cache
    
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--name", exe_name,
        "--distpath", dist_folder,
        "--workpath", "build_temp",
        "--specpath", "build_temp",
        "--clean",
        script_name
    ]
    
    subprocess.check_call(cmd)
    print(f"Configured {exe_name} successfully.")

def create_distribution():
    print("=========================================")
    print("   BUILDING CLUSTER DISTRIBUTION")
    print("=========================================")
    
    check_pyinstaller()
    
    # Clean previous builds
    if os.path.exists("dist_master"): shutil.rmtree("dist_master")
    if os.path.exists("dist_worker"): shutil.rmtree("dist_worker")
    if os.path.exists("build_temp"): shutil.rmtree("build_temp")
    
    os.makedirs("dist_master", exist_ok=True)
    
    # Build Master Components
    # 1. Master Launcher
    build_exe("master_launcher.py", "MasterNode", "dist_master")
    
    # Copy required scripts to master folder
    # Orchestrator and Dashboard need to be source files for Ray/Uvicorn
    shutil.copy("cluster_orchestrator.py", "dist_master/cluster_orchestrator.py")
    shutil.copy("web_dashboard.py", "dist_master/web_dashboard.py")
    shutil.copy("api_client_example.py", "dist_master/api_client_example.py")
    
    # Copy static assets for dashboard
    if os.path.exists("static"):
        if os.path.exists("dist_master/static"): shutil.rmtree("dist_master/static")
        shutil.copytree("static", "dist_master/static")
    
    print("Master Distribution Created in /dist_master")
    
    # Build Worker Components
    # 1. Worker Agent
    os.makedirs("dist_worker", exist_ok=True)
    build_exe("worker_agent.py", "WorkerNode", "dist_worker")
    
    print("Worker Distribution Created in /dist_worker")
    
    # Cleanup
    if os.path.exists("build_temp"): shutil.rmtree("build_temp")
    
    print("\n=========================================")
    print("   BUILD COMPLETE")
    print("=========================================")
    print("1. Copy 'dist_master' folder to your Main PC.")
    print("2. Run 'MasterNode.exe'.")
    print("---")
    print("1. Copy 'dist_worker' folder to other PCs.")
    print("2. Run 'WorkerNode.exe'.")
    print("=========================================")

if __name__ == "__main__":
    create_distribution()
