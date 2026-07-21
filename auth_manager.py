"""
Orbital AI — Authentication & Security Manager
Handles admin password (SHA-256 hash) and cluster token management.
"""
import hashlib
import json
import os
import secrets
import uuid

# Config stored in %APPDATA%/Orbital/
APPDATA = os.getenv("APPDATA") or os.path.expanduser("~")
CONFIG_DIR = os.path.join(APPDATA, "Orbital")
os.makedirs(CONFIG_DIR, exist_ok=True)

AUTH_FILE = os.path.join(CONFIG_DIR, "auth.json")
ROLE_FILE = os.path.join(CONFIG_DIR, "role.json")


class AuthManager:
    """Manages admin password and cluster authentication tokens."""

    def __init__(self):
        self._auth_data = self._load_auth()

    # ─── Internal ────────────────────────────────────────────────────────

    def _load_auth(self) -> dict:
        if os.path.exists(AUTH_FILE):
            try:
                with open(AUTH_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_auth(self):
        with open(AUTH_FILE, "w") as f:
            json.dump(self._auth_data, f, indent=2)

    @staticmethod
    def _hash_password(password: str) -> str:
        """SHA-256 hash with salt."""
        salt = secrets.token_hex(16)
        hashed = hashlib.sha256((salt + password).encode()).hexdigest()
        return f"{salt}:{hashed}"

    @staticmethod
    def _verify_hash(password: str, stored_hash: str) -> bool:
        """Verify password against stored salt:hash."""
        try:
            salt, hashed = stored_hash.split(":", 1)
            return hashlib.sha256((salt + password).encode()).hexdigest() == hashed
        except Exception:
            return False

    # ─── Admin Password ──────────────────────────────────────────────────

    def is_first_run(self) -> bool:
        """No admin password set yet — first installation."""
        return "admin_password_hash" not in self._auth_data

    def set_admin_password(self, password: str):
        """Set admin password (first run or reset)."""
        self._auth_data["admin_password_hash"] = self._hash_password(password)
        # Also generate cluster token on first setup
        if "cluster_token" not in self._auth_data:
            self._auth_data["cluster_token"] = str(uuid.uuid4())
        self._save_auth()

    def verify_admin_password(self, password: str) -> bool:
        """Check admin password."""
        stored = self._auth_data.get("admin_password_hash", "")
        if not stored:
            return False
        return self._verify_hash(password, stored)

    # ─── Cluster Token ───────────────────────────────────────────────────

    def get_cluster_token(self) -> str:
        """Get current cluster token."""
        return self._auth_data.get("cluster_token", "")

    def regenerate_cluster_token(self) -> str:
        """Generate a new cluster token (invalidates old workers)."""
        token = str(uuid.uuid4())
        self._auth_data["cluster_token"] = token
        self._save_auth()
        return token

    def validate_worker_token(self, token: str) -> bool:
        """Validate a worker's token against cluster token."""
        return token == self._auth_data.get("cluster_token", "")

    # ─── Role Management ─────────────────────────────────────────────────

    @staticmethod
    def save_role(role: str):
        """Save selected role (admin/worker) for next launch."""
        with open(ROLE_FILE, "w") as f:
            json.dump({"role": role}, f)

    @staticmethod
    def load_role() -> str:
        """Load previously selected role."""
        if os.path.exists(ROLE_FILE):
            try:
                with open(ROLE_FILE, "r") as f:
                    data = json.load(f)
                    return data.get("role", "")
            except Exception:
                pass
        return ""

    # ─── Worker Token Storage (worker side) ──────────────────────────────

    @staticmethod
    def save_worker_token(token: str):
        """Save cluster token on worker machine."""
        config_path = os.path.join(CONFIG_DIR, "worker_token.json")
        with open(config_path, "w") as f:
            json.dump({"token": token}, f)

    @staticmethod
    def load_worker_token() -> str:
        """Load saved cluster token on worker machine."""
        config_path = os.path.join(CONFIG_DIR, "worker_token.json")
        if os.path.exists(config_path):
            try:
                with open(config_path, "r") as f:
                    return json.load(f).get("token", "")
            except Exception:
                pass
        return ""
