"""Bounded inventory endpoint and traversal-safe static boot server."""

from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import unquote, urlsplit

from .core import write_private


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, run, **kwargs):
        self.run = run
        super().__init__(*args, directory=str(run.root / "http"), **kwargs)

    def log_message(self, format_string, *args):
        # Never log headers, POST bodies, credentials or seed contents.
        print("http", self.command, urlsplit(self.path).path[:240], flush=True)

    def list_directory(self, path):
        self.send_error(403, "Directory listing disabled")
        return None

    def send_head(self):
        root = (self.run.root / "http").resolve()
        raw = unquote(urlsplit(self.path).path)
        candidate = (root / raw.lstrip("/")).resolve()
        if not candidate.is_relative_to(root) or not candidate.is_file():
            self.send_error(404)
            return None
        return super().send_head()

    def do_POST(self):
        expected = "/report/" + self.run.data["run_id"]
        if self.path != expected or self.client_address[0] != self.run.config["target_ip"]:
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 128 * 1024:
                self.send_error(413)
                return
            self.connection.settimeout(10)
            report = json.loads(self.rfile.read(length))
            if not isinstance(report, dict) or self.run.config["target_mac"] not in report.get("macs", []):
                self.send_error(400)
                return
            if not isinstance(report.get("disks"), list) or not report.get("boot_id"):
                self.send_error(400)
                return
            report["received_at"] = datetime.now(timezone.utc).isoformat()
            report["run_id"] = self.run.data["run_id"]
            write_private(self.run.root / "reports/installer.json", json.dumps(report, indent=2) + "\n")
            self.send_response(204)
            self.end_headers()
        except (ValueError, OSError):
            self.send_error(400)


def server(run, address=None):
    instance = ThreadingHTTPServer(address or (run.config["server_ip"], run.config["http_port"]), partial(Handler, run=run))
    instance.daemon_threads = True
    instance.request_queue_size = 16
    return instance


def serve(run):
    with server(run) as instance:
        print(f"Boot HTTP bound to {run.config['server_ip']}:{run.config['http_port']}", flush=True)
        instance.serve_forever()
