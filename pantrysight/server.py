"""Tiny local web app for PantrySight (Python standard library only).

Serves web/ and a JSON API:
  GET  /api/samples          list of bundled sample photos
  POST /api/scan             multipart upload (field "image") or form field "sample"
                             optional fields: today=YYYY-MM-DD, correction=YYYY-MM-DD
Nothing leaves the machine: the server binds to localhost by default and the
model runs in-process on the CPU.
"""
from __future__ import annotations

import datetime as dt
import email.parser
import email.policy
import json
import mimetypes
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .pipeline import scan

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
SAMPLES = ROOT / "samples"
MAX_UPLOAD = 15 * 1024 * 1024


def _parse_multipart(content_type: str, body: bytes) -> dict:
    raw = b"Content-Type: " + content_type.encode() + b"\r\nMIME-Version: 1.0\r\n\r\n" + body
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(raw)
    fields: dict = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        payload = part.get_payload(decode=True) or b""
        filename = part.get_filename()
        fields[name] = (filename, payload) if filename else payload.decode("utf-8", "replace")
    return fields


class Handler(BaseHTTPRequestHandler):
    server_version = "PantrySight/0.1"

    def log_message(self, fmt, *args):  # quieter logs
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _file(self, path: Path) -> None:
        if not path.is_file():
            self._json(404, {"error": "not found"})
            return
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        self._send(200, path.read_bytes(), ctype)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._file(WEB / "index.html")
        if path == "/api/samples":
            labels = json.loads((SAMPLES / "labels.json").read_text())
            return self._json(200, labels)
        if path.startswith("/samples/"):
            name = Path(path).name
            return self._file(SAMPLES / name)
        if path.startswith("/web/"):
            return self._file(WEB / Path(path).name)
        self._json(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/scan":
            return self._json(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_UPLOAD:
            return self._json(413, {"error": "image too large (max 15 MB)"})
        body = self.rfile.read(length)
        ctype = self.headers.get("Content-Type", "")
        try:
            if ctype.startswith("multipart/form-data"):
                fields = _parse_multipart(ctype, body)
            else:
                fields = json.loads(body or b"{}")
        except Exception as exc:  # noqa: BLE001
            return self._json(400, {"error": f"bad request: {exc}"})

        tmp = None
        try:
            if isinstance(fields.get("image"), tuple) and fields["image"][1]:
                suffix = Path(fields["image"][0] or "upload.png").suffix or ".png"
                fd = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
                fd.write(fields["image"][1])
                fd.close()
                tmp = Path(fd.name)
                image_path, shown = tmp, "upload"
            elif fields.get("sample"):
                name = Path(str(fields["sample"])).name
                image_path, shown = SAMPLES / name, f"samples/{name}"
                if not image_path.is_file():
                    return self._json(404, {"error": "unknown sample"})
            else:
                return self._json(400, {"error": "send an image or a sample name"})
            today = dt.date.fromisoformat(fields["today"]) if fields.get("today") else dt.date.today()
            correction = fields.get("correction") or None
            if correction:
                dt.date.fromisoformat(correction)
            res = scan(image_path, today, correction=correction)
            out = res.to_dict()
            out["image"] = shown
            return self._json(200, out)
        except Exception as exc:  # noqa: BLE001
            return self._json(500, {"error": str(exc)})
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    from . import vision

    threading.Thread(target=vision.load, daemon=True).start()  # warm up the model
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"PantrySight running at http://{host}:{port}  (VisionPsy2 loads in the background)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
