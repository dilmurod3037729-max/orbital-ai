import os
import sys
from cx_Freeze import setup, Executable

# Ensure static folder exists to prevent build error
if not os.path.exists("static"):
    print("Warning: static/ folder missing. Creating placeholder.")
    os.makedirs("static")
    with open("static/index.html", "w") as f:
        f.write("<h1>Orbital AI Dashboard</h1><p>Static files missing.</p>")

# ─── Unified Build: Admin + Worker in one package ────────────────────────────

build_exe_options = {
    "packages": [
        "os", "sys", "subprocess", "json", "time", "threading",
        "webbrowser", "tkinter", "hashlib", "secrets", "uuid",
        "socket", "platform", "logging",
    ],
    "excludes": ["unittest", "test"],
    "include_files": [
        # Core modules
        ("auth_manager.py", "auth_manager.py"),
        ("discovery_service.py", "discovery_service.py"),
        # Admin components
        ("launcher_gui.py", "launcher_gui.py"),
        ("cluster_orchestrator.py", "cluster_orchestrator.py"),
        ("web_dashboard.py", "web_dashboard.py"),
        ("api_client_example.py", "api_client_example.py"),
        # Worker components
        ("worker_agent.py", "worker_agent.py"),
        ("worker_gui.py", "worker_gui.py"),
        # Static assets (dashboard)
        ("static/", "static/"),
    ]
}

# ─── Shortcut Configuration ─────────────────────────────────────────────────

shortcut_table = [
    (
        "DesktopShortcut",        # Shortcut
        "DesktopFolder",          # Directory_
        "Orbital AI",             # Name
        "TARGETDIR",              # Component_
        "[TARGETDIR]OrbitalAI.exe",  # Target
        None,                     # Arguments
        "Orbital AI - Distributed GPU Cluster",  # Description
        None,                     # Hotkey
        None,                     # Icon
        None,                     # IconIndex
        None,                     # ShowCmd
        'TARGETDIR'               # WkDir
    ),
    (
        "StartMenuShortcut",      # Shortcut
        "ProgramMenuFolder",      # Directory_
        "Orbital AI",             # Name
        "TARGETDIR",              # Component_
        "[TARGETDIR]OrbitalAI.exe",  # Target
        None,                     # Arguments
        "Orbital AI - Distributed GPU Cluster",  # Description
        None,                     # Hotkey
        None,                     # Icon
        None,                     # IconIndex
        None,                     # ShowCmd
        'TARGETDIR'               # WkDir
    )
]

# ─── MSI Options ─────────────────────────────────────────────────────────────

bdist_msi_options = {
    "upgrade_code": "{96a85b92-5678-4d37-9204-c5a47683935a}",
    "add_to_path": True,
    "initial_target_dir": r"[ProgramFilesFolder]\Orbital\OrbitalAI",
    "data": {"Shortcut": shortcut_table}
}

# ─── Executable ──────────────────────────────────────────────────────────────
# Base="Win32GUI" hides the console window
base = None
if sys.platform == "win32":
    base = "Win32GUI"

setup(
    name="OrbitalAI",
    version="3.0",
    description="Orbital AI — Distributed GPU Cluster (Admin + Worker)",
    options={
        "build_exe": build_exe_options,
        "bdist_msi": bdist_msi_options
    },
    executables=[
        Executable(
            "orbital_launcher.py",
            base=base,
            target_name="OrbitalAI.exe",
            shortcut_name="Orbital AI",
            shortcut_dir="ProgramMenuFolder"
        )
    ]
)
