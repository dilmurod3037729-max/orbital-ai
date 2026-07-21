import tkinter as tk
from tkinter import ttk, messagebox
import subprocess
import threading
import time
import webbrowser
import os
import sys

from auth_manager import AuthManager
from discovery_service import DiscoveryServer

# Dark Theme Colors
BG_COLOR = "#1e1e2e"
FG_COLOR = "#cdd6f4"
ACCENT_COLOR = "#89b4fa"
BUTTON_BG = "#313244"
BUTTON_ACTIVE = "#45475a"
SUCCESS_COLOR = "#a6e3a1"
ERROR_COLOR = "#f38ba8"

class OrbitalLauncher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Orbital AI Cluster Control")
        self.geometry("600x400")
        self.configure(bg=BG_COLOR)
        self.resizable(False, False)
        
        # State
        self.is_running = False
        self.processes = {}
        self.discovery_server = None
        self.auth = AuthManager()
        
        self.create_widgets()
        
    def create_widgets(self):
        # Header
        header_frame = tk.Frame(self, bg=BG_COLOR)
        header_frame.pack(pady=20, fill="x")
        
        title_lbl = tk.Label(header_frame, text="ORBITAL AI", font=("Segoe UI", 24, "bold"), bg=BG_COLOR, fg=ACCENT_COLOR)
        title_lbl.pack()
        subtitle_lbl = tk.Label(header_frame, text="Distributed Neural Cluster Controller", font=("Segoe UI", 10), bg=BG_COLOR, fg=FG_COLOR)
        subtitle_lbl.pack()
        
        # Status Section
        self.status_frame = tk.Frame(self, bg=BUTTON_BG, padx=20, pady=20)
        self.status_frame.pack(pady=20, padx=40, fill="x")
        
        self.status_lbl = tk.Label(self.status_frame, text="SYSTEM STATUS: OFFLINE", font=("Segoe UI", 12, "bold"), bg=BUTTON_BG, fg=ERROR_COLOR)
        self.status_lbl.pack(side="left")
        
        self.spinner_lbl = tk.Label(self.status_frame, text="⚫", font=("Segoe UI", 12), bg=BUTTON_BG, fg=FG_COLOR)
        self.spinner_lbl.pack(side="right")
        
        # Buttons
        btn_frame = tk.Frame(self, bg=BG_COLOR)
        btn_frame.pack(pady=20)
        
        self.start_btn = self.create_styled_button(btn_frame, "INITIALIZE CLUSTER", self.start_cluster, ACCENT_COLOR)
        self.start_btn.pack(pady=10, fill="x")

        self.setup_btn = self.create_styled_button(btn_frame, "SETUP ENVIRONMENT (WSL)", self.setup_environment, "#fab387") # Orange
        self.setup_btn.pack(pady=10, fill="x")
        
        self.dashboard_btn = self.create_styled_button(btn_frame, "OPEN DASHBOARD", self.open_dashboard, SUCCESS_COLOR)
        self.dashboard_btn.pack(pady=10, fill="x")
        self.dashboard_btn.config(state="disabled", bg=BUTTON_BG) # Disabled initially

        self.stop_btn = self.create_styled_button(btn_frame, "SHUTDOWN SYSTEM", self.stop_cluster, ERROR_COLOR)
        self.stop_btn.pack(pady=10, fill="x")
        self.stop_btn.config(state="disabled", bg=BUTTON_BG)

        # Token display
        token_frame = tk.Frame(self, bg=BUTTON_BG, padx=15, pady=10)
        token_frame.pack(pady=10, padx=40, fill="x")
        
        tk.Label(token_frame, text="Cluster Token:", font=("Segoe UI", 9),
                 bg=BUTTON_BG, fg=FG_COLOR).pack(side="left")
        
        token = self.auth.get_cluster_token() or "—"
        self.token_lbl = tk.Label(token_frame, text=token[:20] + "..." if len(token) > 20 else token,
                                   font=("Consolas", 9), bg=BUTTON_BG, fg=ACCENT_COLOR)
        self.token_lbl.pack(side="left", padx=(8, 0))
        
        copy_btn = tk.Button(token_frame, text="📋", font=("Segoe UI", 9),
                              bg=BUTTON_BG, fg=FG_COLOR, bd=0, cursor="hand2",
                              command=self._copy_token)
        copy_btn.pack(side="right")

        # Footer
        footer = tk.Label(self, text="v3.0.0 | Unified Installer", bg=BG_COLOR, fg=FG_COLOR, font=("Segoe UI", 8))
        footer.pack(side="bottom", pady=10)

    def create_styled_button(self, parent, text, command, hover_color):
        btn = tk.Button(parent, text=text, command=command, font=("Segoe UI", 10, "bold"),
                        bg=BUTTON_BG, fg="white", activebackground=BUTTON_ACTIVE, activeforeground="white",
                        bd=0, padx=40, pady=10, width=30, cursor="hand2")
        return btn

    def _copy_token(self):
        """Copy cluster token to clipboard."""
        token = self.auth.get_cluster_token()
        if token:
            self.clipboard_clear()
            self.clipboard_append(token)
            self.token_lbl.config(text="✅ Nusxalandi!")
            self.after(2000, lambda: self.token_lbl.config(
                text=token[:20] + "..." if len(token) > 20 else token))

    def start_cluster(self):
        if self.is_running: return
        
        self.is_running = True
        self.start_btn.config(state="disabled", bg=BUTTON_BG)
        self.status_lbl.config(text="SYSTEM STATUS: INITIALIZING...", fg="#f9e2af") # Yellow
        
        # Start discovery server for auto-discovery
        token = self.auth.get_cluster_token()
        if token:
            self.discovery_server = DiscoveryServer(cluster_token=token)
            self.discovery_server.start()
        
        threading.Thread(target=self._start_processes, daemon=True).start()

    def _start_processes(self):
        try:
            # Log handling
            log_path = os.path.join(os.path.expanduser("~"), "orbital_launcher.log")
            self.log_file = open(log_path, "w")
            
            # Helper function to log output
            def log_process(name, proc):
                def reader():
                    try:
                        for line in iter(proc.stdout.readline, b''):
                            self.log_file.write(f"[{name}] {line.decode('utf-8', errors='replace')}")
                            self.log_file.flush()
                    except Exception:
                        pass
                threading.Thread(target=reader, daemon=True).start()

            # Windows startupinfo to hide console windows
            startupinfo = None
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            cwd = os.getcwd()
            
            # ═══ STEP 1: Start Dashboard FIRST (native Python — always works) ═══
            self.after(0, lambda: self.status_lbl.config(
                text="SYSTEM STATUS: STARTING DASHBOARD...", fg="#f9e2af"))
            
            cmd_dash = [sys.executable, "-u", "web_dashboard.py"]
            self.processes['dash'] = subprocess.Popen(
                cmd_dash, cwd=cwd, startupinfo=startupinfo,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT
            )
            log_process('DASH', self.processes['dash'])
            time.sleep(2)  # Give dashboard time to start
            
            # Check if dashboard started ok
            if self.processes['dash'].poll() is not None:
                raise Exception("Dashboard ishga tushmadi! Logni tekshiring.")
            
            # ═══ STEP 2: Try Ray Head (WSL — optional) ═══
            ray_ok = False
            try:
                self.after(0, lambda: self.status_lbl.config(
                    text="SYSTEM STATUS: STARTING RAY...", fg="#f9e2af"))
                
                cmd_ray = "wsl bash -l -c 'ray stop 2>/dev/null; ray start --head --port=6379 --dashboard-host=0.0.0.0 --disable-usage-stats'"
                ray_proc = subprocess.Popen(
                    cmd_ray, shell=True, startupinfo=startupinfo,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT
                )
                # Wait for Ray to finish starting (not --block)
                ray_proc.wait(timeout=30)
                if ray_proc.returncode == 0:
                    ray_ok = True
                    self.log_file.write("[RAY] Ray head started successfully\n")
                else:
                    output = ray_proc.stdout.read().decode('utf-8', errors='replace')
                    self.log_file.write(f"[RAY] Failed: {output}\n")
            except subprocess.TimeoutExpired:
                ray_proc.terminate()
                self.log_file.write("[RAY] Timeout — Ray may not be installed in WSL\n")
            except FileNotFoundError:
                self.log_file.write("[RAY] WSL not available\n")
            except Exception as e:
                self.log_file.write(f"[RAY] Error: {e}\n")
            
            # ═══ STEP 3: Start Orchestrator (WSL or Native Fallback) ═══
            if ray_ok:
                try:
                    self.after(0, lambda: self.status_lbl.config(
                        text="SYSTEM STATUS: STARTING CLUSTER ORCH...", fg="#f9e2af"))
                    
                    drive = cwd[0].lower()
                    path = cwd[2:].replace("\\", "/")
                    wsl_path = f"/mnt/{drive}{path}"
                    
                    cmd_orch = f"wsl bash -l -c 'cd \"{wsl_path}\" && serve run cluster_orchestrator:deployment'"
                    self.processes['orch'] = subprocess.Popen(
                        cmd_orch, shell=True, startupinfo=startupinfo,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT
                    )
                    log_process('ORCH(WSL)', self.processes['orch'])
                    time.sleep(3)
                except Exception as e:
                    self.log_file.write(f"[ORCH(WSL)] Error: {e}\n")
                    ray_ok = False # Fallback to native if WSL orch fails
            
            # Sub-step 3.5: Native Fallback Orchestrator if WSL Ray failed
            if not ray_ok:
                try:
                    self.after(0, lambda: self.status_lbl.config(
                        text="SYSTEM STATUS: STARTING NATIVE ORCH...", fg="#f9e2af"))
                        
                    cmd_orch_native = [sys.executable, "-u", "native_orchestrator.py"]
                    self.processes['orch'] = subprocess.Popen(
                        cmd_orch_native, cwd=cwd, startupinfo=startupinfo,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT
                    )
                    log_process('ORCH(NATIVE)', self.processes['orch'])
                    time.sleep(3)
                except Exception as e:
                    self.log_file.write(f"[ORCH(NATIVE)] Error: {e}\n")
            
            # Update UI
            if ray_ok:
                self.after(0, self._on_start_success)
            else:
                self.after(0, self._on_start_native_only)
            
        except Exception as e:
            print(e)
            self.after(0, lambda err=e: messagebox.showerror("Xato", str(err)))

    def _on_start_success(self):
        self.status_lbl.config(text="SYSTEM STATUS: OPERATIONAL", fg=SUCCESS_COLOR)
        self.dashboard_btn.config(state="normal", bg=SUCCESS_COLOR, fg="black")
        self.stop_btn.config(state="normal", bg=ERROR_COLOR)
        self.spinner_lbl.config(text="🟢")
        
        # Auto open dashboard
        webbrowser.open("http://localhost:8501")

    def _on_start_native_only(self):
        """Dashboard and Native Orchestrator work, but WSL Ray failed."""
        self.status_lbl.config(text="OPERATIONAL (Native Mode)", fg="#a6e3a1") # Green
        self.dashboard_btn.config(state="normal", bg=SUCCESS_COLOR, fg="black")
        self.stop_btn.config(state="normal", bg=ERROR_COLOR)
        self.spinner_lbl.config(text="⚡") # Lightning for native
        
        # Auto open dashboard anyway
        webbrowser.open("http://localhost:8501")

    def open_dashboard(self):
        webbrowser.open("http://localhost:8501")

    def setup_environment(self):
        msg = "This will open a terminal to install AI dependencies (Ray, vLLM, FastAPI) inside WSL.\n\nType 'Y' if prompted.\nEnsure you have internet connection."
        if not messagebox.askokcancel("Setup Environment", msg):
            return

        # Create a temporary batch file to avoid quoting hell
        import tempfile
        try:
            # Create temp file manually to ensure we can close and run it
            fd, path = tempfile.mkstemp(suffix=".bat", text=True)
            with os.fdopen(fd, 'w') as f:
                f.write('@echo off\n')
                f.write('echo INSTALLING AI DEPENDENCIES...\n')
                f.write('echo Step 1/2: System Packages (Root)...\n')
                f.write('wsl -u root bash -c "apt update && apt install -y python3 python3-pip"\n')
                f.write('echo.\n')
                f.write('echo Step 2/2: Python AI Packages (User)...\n')
                # Splitting pip install to ensure success
                f.write('wsl bash -l -c "pip install --upgrade pip"\n')
                f.write('wsl bash -l -c "pip install ray[serve] vllm uvicorn fastapi requests click starlette h11"\n')
                f.write('echo.\n')
                f.write('echo SETUP COMPLETE! You can close this window now.\n')
                f.write('pause\n')
                f.write(f'del "{path}"\n') # Self-delete

            # Run the batch file in a new window
            subprocess.run(f'start cmd /c "{path}"', shell=True)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start setup: {e}")

    def stop_cluster(self):
        if not self.is_running: return
        
        self.status_lbl.config(text="SYSTEM STATUS: SHUTTING DOWN...", fg=ERROR_COLOR)
        
        # Stop discovery server
        if self.discovery_server:
            self.discovery_server.stop()
            self.discovery_server = None
        
        # Kill python processes
        for p in self.processes.values():
            p.terminate()
        
        # Hard kill ray
        subprocess.run("wsl bash -c 'ray stop'", shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
        
        self.processes = {}
        self.is_running = False
        
        self.status_lbl.config(text="SYSTEM STATUS: OFFLINE", fg=ERROR_COLOR)
        self.spinner_lbl.config(text="⚫")
        self.start_btn.config(state="normal", bg=BUTTON_BG)
        self.dashboard_btn.config(state="disabled", bg=BUTTON_BG)
        self.stop_btn.config(state="disabled", bg=BUTTON_BG)

if __name__ == "__main__":
    app = OrbitalLauncher()
    app.mainloop()
