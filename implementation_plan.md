# MSI Deployment Plan

## Goal Description

The user wants the project in `D:\Projects\spatial ai` and requires `.msi` installers instead of just `.exe` files.

## Proposed Changes

1. **Migrate Codebase**: Move all scripts (`cluster_orchestrator.py`, `dashboard.py`, `worker_agent.py`, etc.) to `D:\Projects\spatial ai`.
2. **Create MSI Builder**: Create `build_msi.py` using `cx_Freeze`. This library can convert Python scripts into Windows MSI installers (`bdist_msi`).
3. **Generate MSIs**:
    * `MasterNode-1.0-win64.msi`: Installs the Master Node components.
    * `WorkerNode-1.0-win64.msi`: Installs the Worker Agent.

## Verification

* Run `python build_msi.py` in the new directory.
* Verify `dist/` contains the `.msi` files.
