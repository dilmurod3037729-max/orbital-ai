import sys
from cx_Freeze import setup, Executable

build_exe_options = {
    "packages": ["os", "sys", "subprocess", "json", "time"],
    "excludes": ["tkinter", "unittest"],
    "include_files": [
        ("start_worker.bat", "start_worker.bat")
    ]
}

bdist_msi_options_worker = {
    "upgrade_code": "{85a85b92-5678-4d37-9204-c5a47683935b}",
    "add_to_path": True,
    "initial_target_dir": r"[ProgramFilesFolder]\Orbital\WorkerNode",
}

setup(
    name="OrbitalWorkerNode",
    version="1.1",
    description="Distributed AI Worker Agent (Auto-Setup)",
    options={
        "build_exe": build_exe_options,
        "bdist_msi": bdist_msi_options_worker
    },
    executables=[Executable("worker_agent.py", base="Console", target_name="WorkerNode.exe")]
)
