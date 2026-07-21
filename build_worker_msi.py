import sys
from cx_Freeze import setup, Executable

# Dependencies
build_exe_options = {
    "packages": ["os", "sys", "subprocess", "json", "time", "socket", "platform"],
    "excludes": ["unittest", "tkinter"],
    "include_files": [
        ("worker_agent.py", "worker_agent.py")
    ]
}

# Shortcut Configuration
shortcut_table = [
    (
        "DesktopShortcut",        # Shortcut
        "DesktopFolder",          # Directory_
        "Orbital Worker Node",    # Name
        "TARGETDIR",              # Component_
        "[TARGETDIR]Orbital Worker.exe",# Target
        None,                     # Arguments
        None,                     # Description
        None,                     # Hotkey
        None,                     # Icon
        None,                     # IconIndex
        None,                     # ShowCmd
        'TARGETDIR'               # WkDir
    ),
    (
        "StartMenuShortcut",      # Shortcut
        "ProgramMenuFolder",      # Directory_
        "Orbital Worker Node",    # Name
        "TARGETDIR",              # Component_
        "[TARGETDIR]Orbital Worker.exe",# Target
        None,                     # Arguments
        None,                     # Description
        None,                     # Hotkey
        None,                     # Icon
        None,                     # IconIndex
        None,                     # ShowCmd
        'TARGETDIR'               # WkDir
    )
]

# MSI Options
bdist_msi_options = {
    "upgrade_code": "{58a2307e-1234-4d37-9204-c5a47683935b}", # Unique ID for Worker
    "add_to_path": False,
    "initial_target_dir": r"[LocalAppDataFolder]\Orbital\WorkerNode",
    "data": {"Shortcut": shortcut_table}
}

base = None
# Console base allows seeing the output which is useful for the worker agent
if sys.platform == "win32":
    base = "Console" 

setup(
    name="OrbitalWorkerNode",
    version="2.0",
    description="Orbital AI Distributed Cluster Worker",
    options={
        "build_exe": build_exe_options,
        "bdist_msi": bdist_msi_options
    },
    executables=[
        Executable(
            "worker_agent.py", 
            base=base, 
            target_name="Orbital Worker.exe",
            shortcut_name="Orbital Worker Node",
            shortcut_dir="ProgramMenuFolder"
        )
    ]
)
