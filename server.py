#!/usr/bin/env python3
"""AirGrab relay: serves the two pages over HTTPS and relays the grab/drop handshake.

  phone  -> /p     pick a photo, grab it in the air with a fist, open your palm to throw
  laptop -> /l     watches its own webcam; the photo lands where your palm appears

Stdlib only. No pip installs.
"""
import base64
import json
import os
import socket
import ssl
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "docs")
PORT = int(os.environ.get("AIRGRAB_PORT", "8443"))
MAX_BATCH = 5
HTTP_PORT = int(os.environ.get("AIRGRAB_HTTP_PORT", "8080"))
CERT = os.path.join(HERE, "cert.pem")
KEY = os.path.join(HERE, "key.pem")

LOCK = threading.Lock()
STATE = {"pending": None, "seq": 0, "released": False, "done": [], "events": []}


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def log(*a):
    print(f"[{time.strftime('%H:%M:%S')}]", *a, flush=True)


def _event(kind, **kw):
    ev = {"kind": kind, "t": time.time(), **kw}
    STATE["events"].append(ev)
    del STATE["events"][:-50]
    return ev


def port_busy(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, fmt, *args):  # quieter than the default
        if "/api/" in (self.path or ""):
            return
        log("%s %s" % (self.address_string(), fmt % args))

    # ---------- helpers ----------
    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return {}

    # ---------- routes ----------
    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/p", "/l"):
            return self._page()
        if path == "/api/pending":
            with LOCK:
                return self._json({
                    "pending": STATE["pending"],
                    "released": STATE["released"],
                    "seq": STATE["seq"],
                })
        if path == "/api/info":
            return self._json({"lan": lan_ip(), "port": PORT,
                               "plain": bool(os.environ.get("AIRGRAB_PLAIN"))})
        if path == "/api/events":
            with LOCK:
                return self._json({"events": STATE["events"][-20:]})
        if path == "/api/log":
            with LOCK:
                return self._json({"done": STATE["done"][-10:]})
        return super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        data = self._body()
        if path == "/api/grab":
            imgs = data.get("imgs")
            if isinstance(imgs, str):
                imgs = [imgs]
            if not imgs and data.get("img"):
                imgs = [data["img"]]
            imgs = [x for x in (imgs or []) if isinstance(x, str) and x.startswith("data:image")]
            imgs = imgs[:MAX_BATCH]
            if not imgs:
                return self._json({"ok": False, "err": "no image"}, 400)
            with LOCK:
                STATE["seq"] += 1
                STATE["released"] = False
                STATE["pending"] = {
                    "id": STATE["seq"],
                    "imgs": imgs,
                    "t": time.time(),
                    "src": data.get("src") or "phone",
                }
                _event("grab", id=STATE["seq"], n=len(imgs))
            log("grab #%s (%d images, %.0f KB)" % (
                STATE["seq"], len(imgs), sum(len(x) for x in imgs) / 1024))
            return self._json({"ok": True, "id": STATE["seq"]})

        if path == "/api/release":
            with LOCK:
                STATE["released"] = True
                if STATE["pending"]:
                    _event("release", id=STATE["pending"]["id"])
            log("released")
            return self._json({"ok": True})

        if path == "/api/cancel":
            with LOCK:
                STATE["pending"] = None
                STATE["released"] = False
                _event("cancel")
            log("cancelled")
            return self._json({"ok": True})

        if path == "/api/drop":
            with LOCK:
                p = STATE["pending"]
                STATE["done"].append({"id": (p or {}).get("id"), "where": data.get("where"), "t": time.time()})
                STATE["pending"] = None
                STATE["released"] = False
                _event("drop", id=(p or {}).get("id"), where=data.get("where"))
            log("dropped at", data.get("where"))
            return self._json({"ok": True})

        return self._json({"ok": False, "err": "unknown"}, 404)

    def _page(self):
        p = os.path.join(ROOT, "index.html")
        with open(p, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def guess_type(self, path):
        p = str(path).lower()
        if p.endswith(".mjs"):
            return "text/javascript"
        if p.endswith(".wasm"):
            return "application/wasm"
        if p.endswith(".task"):
            return "application/octet-stream"
        return super().guess_type(path)


class Redirect(SimpleHTTPRequestHandler):
    def do_GET(self):
        host = self.headers.get("Host", "").split(":")[0] or lan_ip()
        self.send_response(302)
        self.send_header("Location", f"https://{host}:{PORT}{self.path}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *a):
        pass


def main():
    if not (os.path.exists(CERT) and os.path.exists(KEY)):
        sys.exit("cert.pem / key.pem missing - run make-cert.sh first")

    for p in (PORT, HTTP_PORT):
        if port_busy(p):
            sys.exit(f"port {p} is already in use - another AirGrab is probably running")

    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    if os.environ.get("AIRGRAB_PLAIN"):
        log("WARNING: plain HTTP mode (test only) - camera will be blocked on phones")
    else:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(CERT, KEY)
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)

    redir = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), Redirect)
    threading.Thread(target=redir.serve_forever, daemon=True).start()

    ip = lan_ip()
    log("AirGrab up.")
    log(f"  phone  : https://{ip}:{PORT}/p")
    log(f"  laptop : https://{ip}:{PORT}/l   (or https://localhost:{PORT}/l)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log("bye")


if __name__ == "__main__":
    main()
