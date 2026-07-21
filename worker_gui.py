"""
Orbital AI v3.0 — Worker GUI
Premium dark-theme GUI for Worker nodes.
Features: Auto-discovery, GPU monitoring, auto-reconnect, system tray.
"""
import tkinter as tk
from tkinter import messagebox
import threading
import time
import subprocess
import platform
import socket
import json
import os
import sys

# ─── Dark Theme ──────────────────────────────────────────────────────────────
BG_DARK = "#0f0f1a"
BG_CARD = "#1a1a2e"
BG_INPUT = "#16213e"
FG_PRIMARY = "#e0e0ff"
FG_DIM = "#8888aa"
ACCENT_BLUE = "#4fc3f7"
ACCENT_GREEN = "#69f0ae"
ACCENT_RED = "#ff5252"
ACCENT_YELLOW = "#ffd740"
ACCENT_PURPLE = "#bb86fc"

# Config
APPDATA = os.getenv("APPDATA") or os.path.expanduser("~")
CONFIG_DIR = os.path.join(APPDATA, "Orbital")
os.makedirs(CONFIG_DIR, exist_ok=True)
WORKER_CONFIG = os.path.join(CONFIG_DIR, "worker_config.json")


def load_worker_config() -> dict:
    if os.path.exists(WORKER_CONFIG):
        try:
            with open(WORKER_CONFIG, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_worker_config(config: dict):
    with open(WORKER_CONFIG, "w") as f:
        json.dump(config, f, indent=2)


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class WorkerGUI(tk.Tk):
    """Premium Worker GUI with auto-discovery and GPU monitoring."""

    def __init__(self):
        super().__init__()

        self.title("Orbital AI — Worker Node")
        self.geometry("560x700")
        self.configure(bg=BG_DARK)
        self.resizable(False, False)

        # Center window
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 560) // 2
        y = (self.winfo_screenheight() - 700) // 2
        self.geometry(f"560x700+{x}+{y}")

        # State
        self.is_connected = False
        self.is_connecting = False
        self.master_ip = ""
        self.cluster_token = ""
        self.gpu_info = []
        self.ray_process = None
        self.heartbeat_thread = None
        self._stop_event = threading.Event()

        self._build_ui()
        self._detect_gpu()

        # Auto-discovery on start
        self.after(500, self._auto_discover)

        # Handle window close
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        """Build the full UI."""

        # ── Header ────────────────────────────────────────────────────
        header = tk.Frame(self, bg=BG_DARK)
        header.pack(pady=(25, 5), fill="x", padx=30)

        title_frame = tk.Frame(header, bg=BG_DARK)
        title_frame.pack(side="left")

        tk.Label(title_frame, text="ORBITAL", font=("Segoe UI", 22, "bold"),
                 bg=BG_DARK, fg=ACCENT_BLUE).pack(side="left")
        tk.Label(title_frame, text="AI", font=("Segoe UI", 22, "bold"),
                 bg=BG_DARK, fg=ACCENT_PURPLE).pack(side="left", padx=(4, 0))
        tk.Label(title_frame, text="WORKER", font=("Segoe UI", 10),
                 bg=BG_DARK, fg=FG_DIM).pack(side="left", padx=(10, 0), pady=(6, 0))

        # Status badge on right
        self.status_badge = tk.Label(header, text="⚫ OFFLINE",
                                      font=("Segoe UI", 10, "bold"),
                                      bg=BG_DARK, fg=ACCENT_RED)
        self.status_badge.pack(side="right", pady=(4, 0))

        # ── Connection Card ───────────────────────────────────────────
        conn_card = tk.Frame(self, bg=BG_CARD, padx=20, pady=18)
        conn_card.pack(padx=30, pady=(15, 10), fill="x")

        tk.Label(conn_card, text="🔗  ULANISH", font=("Segoe UI", 12, "bold"),
                 bg=BG_CARD, fg=FG_PRIMARY).pack(anchor="w", pady=(0, 12))

        # Discovery status
        self.discovery_label = tk.Label(conn_card, text="🔍 Auto-discovery...",
                                         font=("Segoe UI", 9),
                                         bg=BG_CARD, fg=ACCENT_YELLOW)
        self.discovery_label.pack(anchor="w", pady=(0, 8))

        # Master IP
        ip_frame = tk.Frame(conn_card, bg=BG_CARD)
        ip_frame.pack(fill="x", pady=(0, 8))

        tk.Label(ip_frame, text="Admin IP:", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_DIM).pack(side="left")

        self.ip_entry = tk.Entry(ip_frame, font=("Segoe UI", 11),
                                  bg=BG_INPUT, fg=FG_PRIMARY,
                                  insertbackground=ACCENT_BLUE,
                                  relief="flat", bd=0, width=20)
        self.ip_entry.pack(side="left", padx=(8, 0), ipady=5, fill="x", expand=True)

        # Load saved IP
        config = load_worker_config()
        if config.get("master_ip"):
            self.ip_entry.insert(0, config["master_ip"])

        # Token
        token_frame = tk.Frame(conn_card, bg=BG_CARD)
        token_frame.pack(fill="x", pady=(0, 12))

        tk.Label(token_frame, text="Token:", font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_DIM).pack(side="left")

        self.token_entry = tk.Entry(token_frame, font=("Segoe UI", 11),
                                     bg=BG_INPUT, fg=FG_PRIMARY,
                                     insertbackground=ACCENT_BLUE,
                                     relief="flat", bd=0, width=20)
        self.token_entry.pack(side="left", padx=(8, 0), ipady=5, fill="x", expand=True)

        # Load saved token
        if config.get("cluster_token"):
            self.token_entry.insert(0, config["cluster_token"])

        # Buttons
        btn_frame = tk.Frame(conn_card, bg=BG_CARD)
        btn_frame.pack(fill="x")

        self.connect_btn = tk.Button(btn_frame, text="⚡ ULANISH",
                                      font=("Segoe UI", 10, "bold"),
                                      bg=ACCENT_GREEN, fg="#000000",
                                      activebackground="#4CAF50",
                                      relief="flat", bd=0, cursor="hand2",
                                      padx=20, pady=8,
                                      command=self._connect)
        self.connect_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self.disconnect_btn = tk.Button(btn_frame, text="⏹ UZISH",
                                         font=("Segoe UI", 10, "bold"),
                                         bg=ACCENT_RED, fg="#ffffff",
                                         activebackground="#D32F2F",
                                         relief="flat", bd=0, cursor="hand2",
                                         padx=20, pady=8,
                                         state="disabled",
                                         command=self._disconnect)
        self.disconnect_btn.pack(side="left", fill="x", expand=True, padx=(5, 0))

        # ── GPU Card ─────────────────────────────────────────────────
        gpu_card = tk.Frame(self, bg=BG_CARD, padx=20, pady=18)
        gpu_card.pack(padx=30, pady=(5, 10), fill="x")

        tk.Label(gpu_card, text="🎮  GPU HOLATI", font=("Segoe UI", 12, "bold"),
                 bg=BG_CARD, fg=FG_PRIMARY).pack(anchor="w", pady=(0, 10))

        self.gpu_container = tk.Frame(gpu_card, bg=BG_CARD)
        self.gpu_container.pack(fill="x")

        self.gpu_placeholder = tk.Label(self.gpu_container,
                                         text="GPU aniqlanmoqda...",
                                         font=("Segoe UI", 9),
                                         bg=BG_CARD, fg=FG_DIM)
        self.gpu_placeholder.pack()

        # ── System Info Card ─────────────────────────────────────────
        info_card = tk.Frame(self, bg=BG_CARD, padx=20, pady=15)
        info_card.pack(padx=30, pady=(5, 10), fill="x")

        tk.Label(info_card, text="📊  TIZIM", font=("Segoe UI", 12, "bold"),
                 bg=BG_CARD, fg=FG_PRIMARY).pack(anchor="w", pady=(0, 8))

        info_grid = tk.Frame(info_card, bg=BG_CARD)
        info_grid.pack(fill="x")

        self._info_row(info_grid, "Kompyuter:", platform.node())
        self._info_row(info_grid, "IP Manzil:", get_local_ip())
        self._info_row(info_grid, "OS:", f"{platform.system()} {platform.release()}")

        self.uptime_label = self._info_row(info_grid, "Ulanish vaqti:", "—")

        # ── Log Card ─────────────────────────────────────────────────
        log_card = tk.Frame(self, bg=BG_CARD, padx=20, pady=15)
        log_card.pack(padx=30, pady=(5, 10), fill="both", expand=True)

        tk.Label(log_card, text="📋  LOG", font=("Segoe UI", 12, "bold"),
                 bg=BG_CARD, fg=FG_PRIMARY).pack(anchor="w", pady=(0, 8))

        self.log_text = tk.Text(log_card, font=("Consolas", 9),
                                 bg=BG_INPUT, fg=FG_DIM,
                                 relief="flat", bd=0, height=6,
                                 state="disabled", wrap="word")
        self.log_text.pack(fill="both", expand=True)

        # ── Footer ───────────────────────────────────────────────────
        tk.Label(self, text="Orbital AI v3.0 · Worker Node",
                 font=("Segoe UI", 8), bg=BG_DARK, fg=FG_DIM).pack(pady=(0, 10))

    def _info_row(self, parent, label, value) -> tk.Label:
        """Create an info row and return the value label."""
        row = tk.Frame(parent, bg=BG_CARD)
        row.pack(fill="x", pady=2)

        tk.Label(row, text=label, font=("Segoe UI", 9),
                 bg=BG_CARD, fg=FG_DIM, width=15, anchor="w").pack(side="left")
        val_label = tk.Label(row, text=value, font=("Segoe UI", 9, "bold"),
                              bg=BG_CARD, fg=FG_PRIMARY, anchor="w")
        val_label.pack(side="left", fill="x")
        return val_label

    def _log(self, msg: str):
        """Add message to log."""
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.config(state="normal")
        self.log_text.insert("end", f"[{timestamp}] {msg}\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    # ─── GPU Detection ───────────────────────────────────────────────────

    def _detect_gpu(self):
        """Detect GPU hardware via nvidia-smi."""
        threading.Thread(target=self._detect_gpu_thread, daemon=True).start()

    def _detect_gpu_thread(self):
        """Background GPU detection."""
        try:
            # Try native nvidia-smi first, then WSL
            for cmd in [
                ["nvidia-smi", "--query-gpu=name,memory.total,memory.free,memory.used",
                 "--format=csv,noheader,nounits"],
                ["wsl", "bash", "-c",
                 "nvidia-smi --query-gpu=name,memory.total,memory.free,memory.used --format=csv,noheader,nounits"],
            ]:
                try:
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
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
                        if gpus:
                            self.gpu_info = gpus
                            self.after(0, self._update_gpu_display)
                            return
                except FileNotFoundError:
                    continue
                except Exception:
                    continue

            self.after(0, lambda: self._update_gpu_display_empty("GPU topilmadi"))
        except Exception as e:
            self.after(0, lambda: self._update_gpu_display_empty(f"GPU xatosi: {e}"))

    def _update_gpu_display(self):
        """Update GPU display with detected info."""
        for w in self.gpu_container.winfo_children():
            w.destroy()

        for i, gpu in enumerate(self.gpu_info):
            gpu_frame = tk.Frame(self.gpu_container, bg=BG_INPUT, padx=12, pady=10)
            gpu_frame.pack(fill="x", pady=(0, 6))

            # GPU name
            name_frame = tk.Frame(gpu_frame, bg=BG_INPUT)
            name_frame.pack(fill="x")

            tk.Label(name_frame, text=f"GPU {i}:",
                     font=("Segoe UI", 9), bg=BG_INPUT, fg=FG_DIM).pack(side="left")
            tk.Label(name_frame, text=gpu["name"],
                     font=("Segoe UI", 9, "bold"), bg=BG_INPUT, fg=ACCENT_GREEN).pack(side="left", padx=(5, 0))

            # VRAM bar
            total = gpu["vram_total_mb"]
            used = gpu["vram_used_mb"]
            pct = int(used / total * 100) if total > 0 else 0

            vram_frame = tk.Frame(gpu_frame, bg=BG_INPUT)
            vram_frame.pack(fill="x", pady=(6, 0))

            tk.Label(vram_frame, text=f"VRAM: {used}MB / {total}MB ({pct}%)",
                     font=("Segoe UI", 8), bg=BG_INPUT, fg=FG_DIM).pack(anchor="w")

            # Progress bar
            bar_bg = tk.Frame(vram_frame, bg="#2a2a4a", height=8)
            bar_bg.pack(fill="x", pady=(3, 0))

            bar_color = ACCENT_GREEN if pct < 60 else ACCENT_YELLOW if pct < 85 else ACCENT_RED
            if pct > 0:
                bar_fill = tk.Frame(bar_bg, bg=bar_color, height=8)
                bar_fill.place(relx=0, rely=0, relwidth=pct / 100, relheight=1)

        self._log(f"GPU aniqlandi: {len(self.gpu_info)} ta")

    def _update_gpu_display_empty(self, msg: str):
        """Show empty GPU state."""
        for w in self.gpu_container.winfo_children():
            w.destroy()
        tk.Label(self.gpu_container, text=f"⚠ {msg}",
                 font=("Segoe UI", 9), bg=BG_CARD, fg=ACCENT_YELLOW).pack()
        self._log(msg)

    # ─── Auto-Discovery ──────────────────────────────────────────────────

    def _auto_discover(self):
        """Try to auto-discover admin on the network."""
        self._log("Auto-discovery boshlandi...")
        self.discovery_label.config(text="🔍 Tarmoqda Admin qidirilmoqda...", fg=ACCENT_YELLOW)
        threading.Thread(target=self._discovery_thread, daemon=True).start()

    def _discovery_thread(self):
        """Background auto-discovery."""
        try:
            from discovery_service import DiscoveryClient
            client = DiscoveryClient(timeout=3.0, retries=3)
            result = client.discover()

            if result:
                admin_ip = result.get("admin_ip", "")
                token = result.get("cluster_token", "")

                self.after(0, lambda: self._on_discovery_success(admin_ip, token))
            else:
                self.after(0, self._on_discovery_failed)

        except Exception as e:
            self.after(0, lambda: self._on_discovery_failed(str(e)))

    def _on_discovery_success(self, admin_ip: str, token: str):
        """Admin found via auto-discovery."""
        self.discovery_label.config(text=f"✅ Admin topildi: {admin_ip}", fg=ACCENT_GREEN)
        self._log(f"Auto-discovery: Admin topildi — {admin_ip}")

        # Fill in the fields
        self.ip_entry.delete(0, tk.END)
        self.ip_entry.insert(0, admin_ip)

        self.token_entry.delete(0, tk.END)
        self.token_entry.insert(0, token)

        # Save
        save_worker_config({"master_ip": admin_ip, "cluster_token": token})

        # Auto-connect after short delay
        self.after(1000, self._connect)

    def _on_discovery_failed(self, error: str = ""):
        """Auto-discovery failed — user must enter IP manually."""
        msg = "⚠ Admin topilmadi — IP qo'lda kiriting"
        if error:
            msg += f" ({error})"
        self.discovery_label.config(text=msg, fg=ACCENT_YELLOW)
        self._log("Auto-discovery: Admin topilmadi")

    # ─── Connection ──────────────────────────────────────────────────────

    def _connect(self):
        """Connect to the admin cluster."""
        if self.is_connected or self.is_connecting:
            return

        master_ip = self.ip_entry.get().strip()
        token = self.token_entry.get().strip()

        if not master_ip:
            messagebox.showwarning("IP kerak", "Admin IP manzilini kiriting.")
            return

        self.master_ip = master_ip
        self.cluster_token = token
        self.is_connecting = True

        # Save config
        save_worker_config({"master_ip": master_ip, "cluster_token": token})

        # Update UI
        self.connect_btn.config(state="disabled", text="⏳ ULANMOQDA...")
        self.status_badge.config(text="🟡 ULANMOQDA...", fg=ACCENT_YELLOW)
        self._log(f"Ulanish: {master_ip}...")

        threading.Thread(target=self._connect_thread, daemon=True).start()

    def _connect_thread(self):
        """Background connection to Ray cluster."""
        try:
            # Report to master dashboard first
            self._report_to_master()

            # Build Ray command
            total_vram_mb = sum(g["vram_total_mb"] for g in self.gpu_info) if self.gpu_info else 0
            resources_arg = ""
            if total_vram_mb > 0:
                resources_arg = f" --resources='{{\"GPU_VRAM_MB\": {total_vram_mb}}}'"

            # Try native Ray first, then WSL
            ray_cmd = None
            for cmd_template in [
                f'ray stop & ray start --address={self.master_ip}:6379{resources_arg} --block',
                f"wsl bash -c 'ray stop; ray start --address={self.master_ip}:6379{resources_arg} --block'",
            ]:
                try:
                    # Quick test if ray is available
                    if cmd_template.startswith("wsl"):
                        test = subprocess.run(["wsl", "bash", "-c", "which ray"],
                                              capture_output=True, timeout=5)
                    else:
                        test = subprocess.run(["ray", "--version"],
                                              capture_output=True, timeout=5)
                    if test.returncode == 0:
                        ray_cmd = cmd_template
                        break
                except FileNotFoundError:
                    continue
                except Exception:
                    continue

            if not ray_cmd:
                self.after(0, lambda: self._on_connect_error("Ray topilmadi. WSL yoki Python Ray o'rnating."))
                return

            self.after(0, lambda: self._log(f"Ray ishga tushmoqda..."))

            # Start Ray process
            startupinfo = None
            if sys.platform == "win32":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            self.ray_process = subprocess.Popen(
                ray_cmd, shell=True,
                startupinfo=startupinfo,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT
            )

            # Wait a bit and check if it started ok
            time.sleep(5)

            if self.ray_process.poll() is not None:
                # Process ended — error
                output = self.ray_process.stdout.read().decode("utf-8", errors="replace")
                self.after(0, lambda: self._on_connect_error(f"Ray xatosi: {output[:200]}"))
                return

            # Success
            self.after(0, self._on_connect_success)

            # Start heartbeat
            self._stop_event.clear()
            self.heartbeat_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
            self.heartbeat_thread.start()

            # Monitor Ray process
            self.ray_process.wait()

            # If we get here, Ray disconnected
            if not self._stop_event.is_set():
                self.after(0, self._on_disconnect)
                # Auto-reconnect
                time.sleep(5)
                if not self._stop_event.is_set():
                    self.after(0, lambda: self._log("Qayta ulanish..."))
                    self._connect_thread()

        except Exception as e:
            self.after(0, lambda: self._on_connect_error(str(e)))

    def _on_connect_success(self):
        """Connected successfully."""
        self.is_connected = True
        self.is_connecting = False
        self.status_badge.config(text="🟢 ONLINE", fg=ACCENT_GREEN)
        self.connect_btn.config(state="disabled", text="✅ ULANGAN")
        self.disconnect_btn.config(state="normal")
        self.ip_entry.config(state="disabled")
        self.token_entry.config(state="disabled")
        self._log(f"✅ Klasterga ulandi: {self.master_ip}")

        # Start uptime counter
        self._connect_time = time.time()
        self._update_uptime()

    def _on_connect_error(self, error: str):
        """Connection failed."""
        self.is_connecting = False
        self.status_badge.config(text="⛔ XATO", fg=ACCENT_RED)
        self.connect_btn.config(state="normal", text="⚡ ULANISH")
        self._log(f"❌ Ulanish xatosi: {error}")

    def _on_disconnect(self):
        """Disconnected from cluster."""
        self.is_connected = False
        self.is_connecting = False
        self.status_badge.config(text="🟡 UZILDI", fg=ACCENT_YELLOW)
        self.connect_btn.config(state="normal", text="⚡ ULANISH")
        self.disconnect_btn.config(state="disabled")
        self.ip_entry.config(state="normal")
        self.token_entry.config(state="normal")
        self._log("⚠ Klasterdan uzildi")

    def _disconnect(self):
        """Manually disconnect."""
        self._stop_event.set()

        if self.ray_process:
            self.ray_process.terminate()
            try:
                # Also stop ray service
                startupinfo = None
                if sys.platform == "win32":
                    startupinfo = subprocess.STARTUPINFO()
                    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                subprocess.run("wsl bash -c 'ray stop'", shell=True,
                               startupinfo=startupinfo, timeout=10)
            except Exception:
                pass

        self._on_disconnect()
        self._log("Qo'lda uzildi")

    # ─── Heartbeat ───────────────────────────────────────────────────────

    def _heartbeat_loop(self):
        """Send periodic heartbeat + GPU info to master."""
        while not self._stop_event.is_set():
            try:
                self._report_to_master()
            except Exception:
                pass
            # Wait 15 seconds between heartbeats
            for _ in range(15):
                if self._stop_event.is_set():
                    return
                time.sleep(1)

    def _report_to_master(self):
        """Report GPU info to master dashboard."""
        try:
            import requests

            worker_info = {
                "hostname": platform.node(),
                "ip": get_local_ip(),
                "gpus": self.gpu_info,
                "total_vram_mb": sum(g["vram_total_mb"] for g in self.gpu_info),
                "token": self.cluster_token,
                "uptime": time.time() - getattr(self, '_connect_time', time.time()),
            }
            requests.post(
                f"http://{self.master_ip}:8501/api/worker_report",
                json=worker_info,
                timeout=5,
            )
        except Exception:
            pass

    # ─── Uptime ──────────────────────────────────────────────────────────

    def _update_uptime(self):
        """Update uptime display every second."""
        if self.is_connected and hasattr(self, '_connect_time'):
            elapsed = int(time.time() - self._connect_time)
            hours = elapsed // 3600
            minutes = (elapsed % 3600) // 60
            seconds = elapsed % 60
            self.uptime_label.config(text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")
            self.after(1000, self._update_uptime)
        else:
            self.uptime_label.config(text="—")

    # ─── Cleanup ─────────────────────────────────────────────────────────

    def _on_close(self):
        """Handle window close."""
        if self.is_connected:
            if not messagebox.askokcancel("Chiqish", "Klasterdan uziladi. Chiqishni xohlaysizmi?"):
                return
            self._disconnect()

        self.destroy()


if __name__ == "__main__":
    app = WorkerGUI()
    app.mainloop()
