# Deployment Manual: From Code to Executables

This guide explains how to use the `build_distribution.py` script to generate the **MasterNode.exe** and **WorkerNode.exe** files for easy deployment.

## 1. Building the Installers

You only need to do this ONCE on your development machine.

1. Open a terminal in this folder.
2. Run the build script:

    ```bash
    python build_distribution.py
    ```

3. Wait for the process to finish. It will create two new folders:
    * `dist_master/`: Contains `MasterNode.exe` and necessary Python scripts.
    * `dist_worker/`: Contains `WorkerNode.exe`.

---

## 2. Deploying the Master Node (Your PC)

1. Copy the entire `dist_master` folder to your Desktop or Documents.
2. **Run `MasterNode.exe`**.
    * It will automatically start Ray, the Orchestrator, and the Dashboard.
    * A browser window will open with your Cluster Dashboard.

---

## 3. Deploying Worker Nodes (Other PCs)

1. Copy the `dist_worker` folder to the target machine.
2. **Run `WorkerNode.exe`**.
3. **First Run**: A window will open asking for the **Master IP Address**.
    * Enter the IP of your Master PC (e.g., `192.168.1.50`).
    * The Agent will save this IP to a `worker_config.json` file.
    * It will then connect to the cluster.
4. **Next Runs**: Just run `WorkerNode.exe`. It will read the config and connect automatically.

---

## 4. Troubleshooting

* **"WSL not found"**: The target machine MUST have WSL2 installed (`wsl --install`).
* **Connection Failed**: Ensure both machines have `.wslconfig` set to `networkingMode=mirrored`.
* **Updating the Cluster**: If you modify `cluster_orchestrator.py`, replace the file in your `dist_master` folder and restart `MasterNode.exe`. No need to update workers.
