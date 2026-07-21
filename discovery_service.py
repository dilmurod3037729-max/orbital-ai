"""
Orbital AI — UDP Auto-Discovery Service
Admin broadcasts its presence; Workers discover Admin automatically.
Like qBittorrent peer discovery — no manual IP entry needed.
"""
import json
import socket
import threading
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("orbital_discovery")

DISCOVERY_PORT = 9876
BROADCAST_MAGIC = b"ORBITAL_DISCOVER"
RESPONSE_MAGIC = b"ORBITAL_RESPONSE"
BUFFER_SIZE = 4096


def get_local_ip() -> str:
    """Get local LAN IP address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class DiscoveryServer:
    """
    Runs on ADMIN node.
    Listens for UDP broadcast discovery requests from Workers.
    Responds with admin IP, dashboard port, and cluster token.
    """

    def __init__(self, cluster_token: str, dashboard_port: int = 8501, ray_port: int = 6379):
        self.cluster_token = cluster_token
        self.dashboard_port = dashboard_port
        self.ray_port = ray_port
        self._running = False
        self._thread = None
        self._sock = None

    def start(self):
        """Start the discovery listener in a background thread."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()
        logger.info(f"Discovery server started on UDP port {DISCOVERY_PORT}")

    def stop(self):
        """Stop the discovery listener."""
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
        logger.info("Discovery server stopped")

    def update_token(self, new_token: str):
        """Update the cluster token (after regeneration)."""
        self.cluster_token = new_token

    def _listen_loop(self):
        """Main loop: listen for ORBITAL_DISCOVER broadcasts."""
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._sock.settimeout(2.0)  # Allow periodic check of _running
            self._sock.bind(("", DISCOVERY_PORT))

            logger.info(f"Listening for worker discovery on 0.0.0.0:{DISCOVERY_PORT}")

            while self._running:
                try:
                    data, addr = self._sock.recvfrom(BUFFER_SIZE)
                    if data.startswith(BROADCAST_MAGIC):
                        logger.info(f"Discovery request from {addr[0]}:{addr[1]}")
                        self._respond(addr)
                except socket.timeout:
                    continue
                except Exception as e:
                    if self._running:
                        logger.error(f"Discovery listen error: {e}")
                    break

        except OSError as e:
            logger.error(f"Could not bind discovery port {DISCOVERY_PORT}: {e}")
        finally:
            if self._sock:
                try:
                    self._sock.close()
                except Exception:
                    pass

    def _respond(self, addr):
        """Send admin info back to the requesting worker."""
        response = {
            "admin_ip": get_local_ip(),
            "dashboard_port": self.dashboard_port,
            "ray_port": self.ray_port,
            "cluster_token": self.cluster_token,
        }
        payload = RESPONSE_MAGIC + json.dumps(response).encode("utf-8")
        try:
            self._sock.sendto(payload, addr)
            logger.info(f"Sent discovery response to {addr[0]}")
        except Exception as e:
            logger.error(f"Failed to send discovery response: {e}")


class DiscoveryClient:
    """
    Runs on WORKER node.
    Sends UDP broadcast to find Admin on the local network.
    Returns admin info if found, or None after timeout.
    """

    def __init__(self, timeout: float = 5.0, retries: int = 3):
        self.timeout = timeout
        self.retries = retries

    def discover(self) -> dict | None:
        """
        Send broadcast and wait for admin response.
        Returns dict with admin info or None if not found.
        """
        for attempt in range(1, self.retries + 1):
            logger.info(f"Discovery attempt {attempt}/{self.retries}...")
            result = self._single_attempt()
            if result:
                logger.info(f"Admin found: {result['admin_ip']}:{result['dashboard_port']}")
                return result
            time.sleep(1)

        logger.warning("Auto-discovery failed — admin not found on network")
        return None

    def _single_attempt(self) -> dict | None:
        """One discovery attempt via UDP broadcast."""
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.settimeout(self.timeout)

            # Broadcast to all on discovery port
            sock.sendto(BROADCAST_MAGIC, ("<broadcast>", DISCOVERY_PORT))

            # Wait for response
            data, addr = sock.recvfrom(BUFFER_SIZE)
            if data.startswith(RESPONSE_MAGIC):
                payload = data[len(RESPONSE_MAGIC):]
                info = json.loads(payload.decode("utf-8"))
                info["source_ip"] = addr[0]  # Actual IP we got response from
                return info

        except socket.timeout:
            pass
        except Exception as e:
            logger.error(f"Discovery error: {e}")
        finally:
            if sock:
                sock.close()

        return None


# ─── Quick Test ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "server":
        print("Starting Discovery Server (Admin mode)...")
        server = DiscoveryServer(cluster_token="test-token-12345")
        server.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            server.stop()
    else:
        print("Starting Discovery Client (Worker mode)...")
        client = DiscoveryClient(timeout=3.0, retries=3)
        result = client.discover()
        if result:
            print(f"Found Admin: {json.dumps(result, indent=2)}")
        else:
            print("Admin not found on network.")
