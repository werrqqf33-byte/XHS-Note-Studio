"""Serve the local note studio. No accounts, database or outbound requests."""

import argparse
import base64
import binascii
import json
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from analysis import analyze
from writing import check, compose

ROOT = Path(__file__).resolve().parent
ASSETS = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/studio.css": ("studio.css", "text/css"),
    "/studio.js": ("studio.js", "text/javascript"),
}
LIMIT = 12 * 1024 * 1024


def field(data, name, limit):
    value = data.get(name, "")
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"请检查文本格式，单项上限为 {limit} 字。")
    return value.strip()


def render(data):
    try:
        from visuals import card
    except ImportError:
        raise ValueError("自选照片需要 Pillow。可移除照片改用内置插画，或按 README 安装后重新启动。") from None
    encoded = field(data, "photo", LIMIT)
    try:
        photo = base64.b64decode(encoded, validate=True) if encoded else None
    except (ValueError, binascii.Error):
        raise ValueError("图片内容无效，请重新选择。") from None
    try:
        png, detail = card(
            field(data, "title", 300),
            field(data, "caption", 600),
            photo,
            field(data, "layout", 12) or "auto",
        )
    except (ValueError, OSError) as exc:
        raise ValueError("请检查标题和图片格式。图片上限为 8 MB、1600 万像素、单边 8192 像素。") from exc
    return {"png": base64.b64encode(png).decode("ascii"), "detail": detail}


def process(path, data):
    if not isinstance(data, dict):
        raise ValueError("需要一个数据对象。")
    if path == "/cover":
        return render(data)
    title = field(data, "title", 300)
    body = field(data, "body", 12000)
    facts = field(data, "facts", 6000)
    if path == "/draft":
        topic = field(data, "topic", 120)
        if not topic:
            raise ValueError("请先填写新主题。")
        angle = field(data, "angle", 12) or "auto"
        if angle not in {"auto", "guide", "story", "compare"}:
            raise ValueError("未知写作角度。")
        result = compose(title, body, topic, facts, angle)
        if len(result["body"].encode("utf-16-le")) > 24000:
            raise ValueError("生成的正文超过编辑区上限，请减少要点或合并相近的条目。")
        return result
    notes = data.get("notes", [])
    if not isinstance(notes, list) or any(not isinstance(x, dict) for x in notes):
        raise ValueError("参考笔记格式有误。")
    result = analyze(notes, title, body)
    result["warnings"] = check(title, body, facts) if title or body else []
    return result


class Handler(BaseHTTPRequestHandler):
    """Use only fixed files, explicit routes and same-origin JSON submissions."""

    timeout = 12

    def log_message(self, *args):
        pass

    def reply(self, status, payload, mime="application/json"):
        if not isinstance(payload, bytes):
            payload = json.dumps(payload, ensure_ascii=True, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src data: blob:; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(payload)

    def local_request(self):
        return self.headers.get("Host") == self.server.local_host

    def do_GET(self):
        if not self.local_request():
            return self.reply(403, {})
        if self.path not in ASSETS:
            return self.reply(404, {})
        name, mime = ASSETS[self.path]
        page = (ROOT / name).read_bytes()
        if name == "index.html":
            page = page.replace(b"__LOCAL_NONCE__", self.server.nonce.encode())
        self.reply(200, page, mime)

    def do_POST(self):
        size = self.headers.get("Content-Length", "")
        if not size.isascii() or not size.isdigit() or len(size) > 9 or not 0 < int(size) <= LIMIT:
            return self.reply(413, {"error": "输入过大，请缩小图片或减少笔记。"})
        # Drain the bounded request before closing. On Windows, closing with
        # unread data can reset the connection before the error reaches the UI.
        payload = self.rfile.read(int(size))
        if (
            not self.local_request()
            or self.headers.get("Origin") != self.server.origin
            or self.headers.get("X-Studio") != self.server.nonce
        ):
            return self.reply(403, {"error": "请从启动窗口给出的地址重新打开。"})
        if self.path not in {"/draft", "/review", "/cover"}:
            return self.reply(404, {})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {})
        try:
            data = json.loads(payload.decode("utf-8"))
            result = process(self.path, data)
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            return self.reply(400, {"error": "内容格式有误。"})
        except ValueError as exc:
            return self.reply(400, {"error": str(exc)})
        except Exception:
            return self.reply(500, {"error": "处理未完成。请检查输入内容和安装环境。"})
        self.reply(200, result)


class Studio(ThreadingHTTPServer):
    def __init__(self, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.local_host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.local_host
        self.nonce = secrets.token_hex(24)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--port", type=int, default=0)
    args.add_argument("--no-browser", action="store_true")
    options = args.parse_args()
    with Studio(options.port) as server:
        print(f"XHS Note Studio  {server.origin}/   (Ctrl+C to close)", flush=True)
        if not options.no_browser:
            webbrowser.open(server.origin + "/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
