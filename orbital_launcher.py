"""
Orbital AI v3.0 — Unified Launcher
Single entry point: Role selection (Admin / Worker) with premium dark-theme GUI.
Admin requires password; Worker connects freely.
"""
import tkinter as tk
from tkinter import messagebox
import sys
import os

# ─── Dark Theme ──────────────────────────────────────────────────────────────
BG_DARK = "#0f0f1a"
BG_CARD = "#1a1a2e"
BG_INPUT = "#16213e"
FG_PRIMARY = "#e0e0ff"
FG_DIM = "#8888aa"
ACCENT_BLUE = "#4fc3f7"
ACCENT_PURPLE = "#bb86fc"
ACCENT_GREEN = "#69f0ae"
ACCENT_RED = "#ff5252"
BORDER_COLOR = "#2a2a4a"
HOVER_COLOR = "#252545"


class OrbitalLauncher(tk.Tk):
    """Main launcher — role selection + password authentication."""

    def __init__(self):
        super().__init__()

        # Import auth after tk init to avoid import errors in frozen builds
        from auth_manager import AuthManager
        self.auth = AuthManager()

        self.title("Orbital AI")
        self.geometry("520x620")
        self.configure(bg=BG_DARK)
        self.resizable(False, False)

        # Center window
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 520) // 2
        y = (self.winfo_screenheight() - 620) // 2
        self.geometry(f"520x620+{x}+{y}")

        self.selected_role = None

        # Check if first run (need setup wizard)
        if self.auth.is_first_run():
            self._show_setup_wizard()
        else:
            # Check saved role
            saved_role = self.auth.load_role()
            if saved_role:
                self._show_role_selector(default_role=saved_role)
            else:
                self._show_role_selector()

    def _clear_window(self):
        """Remove all widgets."""
        for w in self.winfo_children():
            w.destroy()

    # ═══════════════════════════════════════════════════════════════════════
    #  FIRST RUN — Setup Wizard
    # ═══════════════════════════════════════════════════════════════════════

    def _show_setup_wizard(self):
        """First-time setup: create admin password + cluster token."""
        self._clear_window()

        # Header
        header = tk.Frame(self, bg=BG_DARK)
        header.pack(pady=(40, 10))

        tk.Label(header, text="ORBITAL", font=("Segoe UI", 28, "bold"),
                 bg=BG_DARK, fg=ACCENT_BLUE).pack(side="left")
        tk.Label(header, text="AI", font=("Segoe UI", 28, "bold"),
                 bg=BG_DARK, fg=ACCENT_PURPLE).pack(side="left", padx=(6, 0))

        tk.Label(self, text="Birinchi marta sozlash", font=("Segoe UI", 11),
                 bg=BG_DARK, fg=FG_DIM).pack(pady=(0, 30))

        # Setup card
        card = tk.Frame(self, bg=BG_CARD, padx=30, pady=30)
        card.pack(padx=40, fill="x")

        tk.Label(card, text="Admin parolni o'rnating",
                 font=("Segoe UI", 13, "bold"), bg=BG_CARD, fg=FG_PRIMARY).pack(anchor="w", pady=(0, 15))

        # Password entry
        tk.Label(card, text="Parol:", font=("Segoe UI", 10),
                 bg=BG_CARD, fg=FG_DIM).pack(anchor="w")
        self.setup_pass1 = tk.Entry(card, show="●", font=("Segoe UI", 12),
                                     bg=BG_INPUT, fg=FG_PRIMARY,
                                     insertbackground=ACCENT_BLUE,
                                     relief="flat", bd=0)
        self.setup_pass1.pack(fill="x", pady=(4, 12), ipady=8)

        tk.Label(card, text="Parolni tasdiqlang:", font=("Segoe UI", 10),
                 bg=BG_CARD, fg=FG_DIM).pack(anchor="w")
        self.setup_pass2 = tk.Entry(card, show="●", font=("Segoe UI", 12),
                                     bg=BG_INPUT, fg=FG_PRIMARY,
                                     insertbackground=ACCENT_BLUE,
                                     relief="flat", bd=0)
        self.setup_pass2.pack(fill="x", pady=(4, 20), ipady=8)

        # Info
        tk.Label(card, text="⚠ Bu parol Admin rejimiga kirish uchun kerak.\n"
                            "Cluster token avtomatik yaratiladi.",
                 font=("Segoe UI", 9), bg=BG_CARD, fg=FG_DIM,
                 justify="left").pack(anchor="w", pady=(0, 15))

        # Setup button
        setup_btn = tk.Button(card, text="✔  SOZLASHNI YAKUNLASH",
                              font=("Segoe UI", 11, "bold"),
                              bg=ACCENT_GREEN, fg="#000000",
                              activebackground="#4CAF50",
                              relief="flat", bd=0, cursor="hand2",
                              padx=20, pady=10,
                              command=self._do_setup)
        setup_btn.pack(fill="x")

        self.setup_pass1.focus_set()
        self.setup_pass2.bind("<Return>", lambda e: self._do_setup())

    def _do_setup(self):
        """Validate and save initial admin password."""
        p1 = self.setup_pass1.get()
        p2 = self.setup_pass2.get()

        if len(p1) < 4:
            messagebox.showwarning("Parol", "Parol kamida 4 ta belgidan iborat bo'lishi kerak.")
            return
        if p1 != p2:
            messagebox.showwarning("Parol", "Parollar mos kelmadi.")
            return

        self.auth.set_admin_password(p1)
        token = self.auth.get_cluster_token()
        messagebox.showinfo("Tayyor!",
                            f"Admin parol o'rnatildi.\n\n"
                            f"Cluster Token:\n{token}\n\n"
                            f"Worker qurilmalarga bu token kerak bo'ladi.")
        self._show_role_selector()

    # ═══════════════════════════════════════════════════════════════════════
    #  ROLE SELECTOR
    # ═══════════════════════════════════════════════════════════════════════

    def _show_role_selector(self, default_role: str = ""):
        """Main screen: choose Admin or Worker."""
        self._clear_window()

        # Header
        header = tk.Frame(self, bg=BG_DARK)
        header.pack(pady=(40, 5))

        tk.Label(header, text="ORBITAL", font=("Segoe UI", 32, "bold"),
                 bg=BG_DARK, fg=ACCENT_BLUE).pack(side="left")
        tk.Label(header, text="AI", font=("Segoe UI", 32, "bold"),
                 bg=BG_DARK, fg=ACCENT_PURPLE).pack(side="left", padx=(6, 0))

        tk.Label(self, text="Distributed GPU Cluster",
                 font=("Segoe UI", 11), bg=BG_DARK, fg=FG_DIM).pack(pady=(0, 5))
        tk.Label(self, text="Rolni tanlang:", font=("Segoe UI", 10),
                 bg=BG_DARK, fg=FG_DIM).pack(pady=(0, 25))

        # Cards container
        cards = tk.Frame(self, bg=BG_DARK)
        cards.pack(padx=30, fill="x")

        # ── ADMIN Card ────────────────────────────────────────────────
        admin_card = tk.Frame(cards, bg=BG_CARD, padx=20, pady=20, cursor="hand2")
        admin_card.pack(fill="x", pady=(0, 15))

        admin_top = tk.Frame(admin_card, bg=BG_CARD)
        admin_top.pack(fill="x")

        tk.Label(admin_top, text="🔐", font=("Segoe UI", 24),
                 bg=BG_CARD, fg=ACCENT_BLUE).pack(side="left", padx=(0, 12))

        admin_text = tk.Frame(admin_top, bg=BG_CARD)
        admin_text.pack(side="left", fill="x", expand=True)

        tk.Label(admin_text, text="ADMIN", font=("Segoe UI", 16, "bold"),
                 bg=BG_CARD, fg=ACCENT_BLUE).pack(anchor="w")
        tk.Label(admin_text, text="Klaster boshqaruvi · Dashboard · Modellar",
                 font=("Segoe UI", 9), bg=BG_CARD, fg=FG_DIM).pack(anchor="w")

        # Admin password field (appears on click)
        self.admin_pass_frame = tk.Frame(admin_card, bg=BG_CARD)

        tk.Label(self.admin_pass_frame, text="Parol:",
                 font=("Segoe UI", 9), bg=BG_CARD, fg=FG_DIM).pack(anchor="w", pady=(10, 2))
        self.admin_pass_entry = tk.Entry(self.admin_pass_frame, show="●",
                                          font=("Segoe UI", 11),
                                          bg=BG_INPUT, fg=FG_PRIMARY,
                                          insertbackground=ACCENT_BLUE,
                                          relief="flat", bd=0)
        self.admin_pass_entry.pack(fill="x", ipady=6, pady=(0, 8))
        self.admin_pass_entry.bind("<Return>", lambda e: self._login_admin())

        admin_login_btn = tk.Button(self.admin_pass_frame, text="KIRISH →",
                                     font=("Segoe UI", 10, "bold"),
                                     bg=ACCENT_BLUE, fg="#000000",
                                     activebackground="#2196F3",
                                     relief="flat", bd=0, cursor="hand2",
                                     padx=15, pady=6,
                                     command=self._login_admin)
        admin_login_btn.pack(fill="x")

        # Click to expand admin card
        for widget in [admin_card, admin_top]:
            widget.bind("<Button-1>", lambda e: self._expand_admin())

        # ── WORKER Card ───────────────────────────────────────────────
        worker_card = tk.Frame(cards, bg=BG_CARD, padx=20, pady=20, cursor="hand2")
        worker_card.pack(fill="x")

        worker_top = tk.Frame(worker_card, bg=BG_CARD)
        worker_top.pack(fill="x")

        tk.Label(worker_top, text="⚡", font=("Segoe UI", 24),
                 bg=BG_CARD, fg=ACCENT_GREEN).pack(side="left", padx=(0, 12))

        worker_text = tk.Frame(worker_top, bg=BG_CARD)
        worker_text.pack(side="left", fill="x", expand=True)

        tk.Label(worker_text, text="WORKER", font=("Segoe UI", 16, "bold"),
                 bg=BG_CARD, fg=ACCENT_GREEN).pack(anchor="w")
        tk.Label(worker_text, text="GPU resurs ulashing · Auto-connect · Parolsiz",
                 font=("Segoe UI", 9), bg=BG_CARD, fg=FG_DIM).pack(anchor="w")

        worker_btn = tk.Button(worker_card, text="ISHGA TUSHIRISH →",
                                font=("Segoe UI", 10, "bold"),
                                bg=ACCENT_GREEN, fg="#000000",
                                activebackground="#4CAF50",
                                relief="flat", bd=0, cursor="hand2",
                                padx=15, pady=8,
                                command=self._launch_worker)
        worker_btn.pack(fill="x", pady=(12, 0))

        # Click anywhere on worker card
        for widget in [worker_card, worker_top]:
            widget.bind("<Button-1>", lambda e: self._launch_worker())

        # ── Footer ────────────────────────────────────────────────────
        footer = tk.Label(self, text="v3.0 · Unified Installer",
                          font=("Segoe UI", 8), bg=BG_DARK, fg=FG_DIM)
        footer.pack(side="bottom", pady=15)

        # Auto-expand if default role is admin
        if default_role == "admin":
            self._expand_admin()

    def _expand_admin(self):
        """Show password field for admin login."""
        self.admin_pass_frame.pack(fill="x", pady=(8, 0))
        self.admin_pass_entry.focus_set()

    def _login_admin(self):
        """Verify admin password and launch admin mode."""
        password = self.admin_pass_entry.get()
        if not password:
            messagebox.showwarning("Parol", "Parolni kiriting.")
            return

        if self.auth.verify_admin_password(password):
            self.auth.save_role("admin")
            self.selected_role = "admin"
            self.destroy()
        else:
            messagebox.showerror("Xato", "Parol noto'g'ri!")
            self.admin_pass_entry.delete(0, tk.END)

    def _launch_worker(self):
        """Launch worker mode (no password needed)."""
        self.auth.save_role("worker")
        self.selected_role = "worker"
        self.destroy()


def main():
    """Main entry point — show role selector, then launch appropriate mode."""
    launcher = OrbitalLauncher()
    launcher.mainloop()

    role = launcher.selected_role

    if role == "admin":
        # Launch Admin GUI (launcher_gui.py)
        from launcher_gui import OrbitalLauncher as AdminGUI
        admin = AdminGUI()
        admin.mainloop()

    elif role == "worker":
        # Launch Worker GUI
        from worker_gui import WorkerGUI
        worker = WorkerGUI()
        worker.mainloop()

    else:
        # User closed without selecting — exit
        sys.exit(0)


if __name__ == "__main__":
    main()
