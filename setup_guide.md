# Distributed GPU Cluster Setup Guide

This guide will help you set up a dynamic, fault-tolerant distributed inference cluster using **Ray** and **vLLM** on Windows machines with NVIDIA GPUs.

## 1. Prerequisites (All Machines)

**CRITICAL**: You must use **WSL2** (Windows Subsystem for Linux) and enable **Mirrored Networking**. This allows all machines on your LAN to see each other's Ray processes without complex port forwarding.

### Step 1: Install WSL2 and Ubuntu

Run this in PowerShell as Administrator:

```powershell
wsl --install
```

*Restart your computer if prompted.*

### Step 2: Enable Mirrored Networking (Windows 11)

1. Open your user directory: `C:\Users\YourUser\`
2. Create a file named `.wslconfig` (if it doesn't exist).
3. Add the following content:

    ```ini
    [wsl2]
    networkingMode=mirrored
    firewall=true
    ```

4. Restart WSL: `wsl --shutdown`

### Step 3: Install Dependencies in WSL (Ubuntu)

Open your Ubuntu terminal (search "Ubuntu" in start menu) and run:

```bash
# update system
sudo apt update && sudo apt upgrade -y

# Install Python and Pip
sudo apt install python3 python3-pip -y

# Install Ray, vLLM, and Dashboard tools
pip install ray[serve] vllm streamlit fastapi uvicorn requests

# Verify CUDA (optional, but good to check)
nvidia-smi
```

*Repeat this on ALL machines (Master and Workers).*

---

## 2. Setting Up the Master Node

The **Master Node** controls the cluster, runs the dashboard, and manages the model.

1. Copy the following files to a folder in your Master PC's WSL environment (e.g., `~/ray_cluster/`):
    * `cluster_orchestrator.py`
    * `dashboard.py`
    * `start_head.bat` (Keep this on Windows side, or run the commands manually)
2. **Run `start_head.bat`**.
    * This will open 3 windows: Ray Head, Orchestrator, and Dashboard.
    * Wait for the Dashboard URL to appear (usually `http://localhost:8501`).
3. Open the Dashboard in your browser. You should see "Active GPUs: 1" (if Master has 1 GPU).

---

## 3. Setting Up Worker Nodes

Worker nodes provide extra GPU power. They join the cluster automatically.

1. Copy `start_worker.bat` to your Worker PC.
2. **Run `start_worker.bat`**.
3. When prompted, enter the **LAN IP Address** of your Master Node.
    * *Tip: Find Master IP by running `ipconfig` in PowerShell on the Master PC. Look for "IPv4 Address".*
4. The script will connect the worker to the cluster.
5. Check the **Master Dashboard**. The "Active GPUs" count should increase!

---

## 4. Using the Cluster

### Deploying a Model

1. Go to the **Dashboard** (`http://localhost:8501`).
2. Select a model from the dropdown (e.g., `facebook/opt-125m` for testing).
3. Click **Deploy Model**.
4. The Orchestrator will calculate the optimal `tensor_parallel_size` based on total GPUs and distribute the model.

### Testing Failover (Dynamic Re-sharding)

1. Start with 2 nodes (Master + Worker). Model is distributed across both.
2. **Close the terminal** on the Worker Node (simulating a crash).
3. Watch the Master Dashboard (or Orchestrator logs).
4. Within ~5-10 seconds, the Orchestrator will detect the node loss.
5. It will **automatically redeploy** the model to the remaining node (Master) with a smaller `tensor_parallel_size`.

---

## Troubleshooting

* **Nodes not connecting?**
  * Ensure `.wslconfig` is configured correctly on **BOTH** machines.
  * Ping the Master IP from the Worker WSL terminal: `ping <MASTER_IP>`.
  * Check Windows Firewall: Allow "Python", "wsl", and ports `6379`, `8265`, `10001-10010`.
* **vLLM crashing?**
  * Ensure all GPUs have enough VRAM for the loaded model.
  * Check logs in the "Orchestrator" terminal window.
