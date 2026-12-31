"""REST API server (Python standard library only — no dependencies).

Endpoints (JSON in, JSON out):

    GET  /health          -> {"status": "ok", "version": ...}
    GET  /version         -> service/version/features summary
    GET  /templates       -> beat-sheet template names
    GET  /templates/<n>   -> one template as JSON + Markdown
    GET  /tts/providers   -> registered TTS providers + voices
    POST /parse           -> validate + summarise a script
    POST /subtitles       -> {"format": "srt"|"ass"|"vtt", "content": ...}
    POST /shots           -> {"shots": [...], "markdown": "..."}
    POST /viral-score     -> scorer dimensions/tips (or {"hook": "..."})
    POST /captions        -> caption + hashtags ({"script": ..., "genre": ...})
    POST /render-command  -> FFmpeg argv + shell string for a render

POST bodies are either the script object itself or ``{"script": {...}}``
(plus endpoint options such as ``"format"``). Errors are JSON
``{"error": message, "code": machine_code, "problems": [...]?}`` with
400 (malformed/empty body), 404 (unknown route), 405 (wrong method,
with an ``Allow`` header), 413 (body too large), 415 (non-JSON
Content-Type) or 422 (script content invalid; ``POST /parse`` itself
returns 200 with ``valid``/``problems`` so creators can inspect them). Run it with
``reelforge serve --port 8000`` or ``python -m reelforge.api``; host,
port, log level and the body-size cap come from ``reelforge.config``
(environment variables documented there). The web demo in ``web/`` is
served at ``/`` when present. This is a local/dev server: no auth, no
rate limiting — do not expose it to the internet as-is.
"""

from __future__ import annotations

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__
from .captions import generate_caption
from .config import DEFAULT_MAX_BODY_BYTES, load_settings, setup_logging
from .render import build_render_command, render_command_string
from .scorer import score_hook, score_script
from .script import parse_script
from .shots import build_shot_list, shot_list_markdown
from .subtitles import estimate_timings, to_ass, to_srt, to_vtt, total_duration
from .templates import TEMPLATES, get_template, template_markdown
from .tts import default_registry

logger = logging.getLogger("reelforge.api")

WEB_DIR = Path(__file__).resolve().parents[1] / "web"
_STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
           "/index.html": ("index.html", "text/html; charset=utf-8"),
           "/app.js": ("app.js", "text/javascript; charset=utf-8"),
           "/style.css": ("style.css", "text/css; charset=utf-8")}
_GET_ROUTES = {"/health", "/version", "/templates", "/tts/providers"}
_POST_ROUTES = {"/parse", "/subtitles", "/shots", "/viral-score",
                "/captions", "/render-command"}
_SUBTITLE_FORMATS = {"ass": to_ass, "srt": to_srt, "vtt": to_vtt}


def _error(status: int, code: str, message: str, **extra) -> tuple[int, dict]:
    return status, {"error": message, "code": code, **extra}


def _extract_script(payload: dict):
    data = payload.get("script", payload)
    if not isinstance(data, dict):
        raise ValueError("script must be a JSON object")
    return parse_script(data)


def handle_request(method: str, path: str, body: bytes = b"",
                   max_body_bytes: int = DEFAULT_MAX_BODY_BYTES
                   ) -> tuple[int, dict]:
    """Pure request router (unit-testable without sockets)."""
    method = (method or "").upper()
    if method == "HEAD":  # HEAD mirrors GET, body suppressed by handler
        method = "GET"
    path = path.split("?", 1)[0].rstrip("/") or "/"
    is_template_detail = path.startswith("/templates/") \
        and path.count("/") == 2
    known = path in _GET_ROUTES or path in _POST_ROUTES or is_template_detail

    if not known:
        return _error(404, "not_found", f"no route for {method} {path}")
    allowed = "GET" if (path in _GET_ROUTES or is_template_detail) else "POST"
    if method != allowed:
        return _error(405, "method_not_allowed",
                      f"{path} requires {allowed}", allow=allowed)

    if method == "GET":
        if path in ("/health", "/version"):
            return 200, {"status": "ok", "service": "reelforge",
                         "version": __version__,
                         "features": ["parse", "subtitles", "shots",
                                      "viral-score", "captions",
                                      "render-command", "templates",
                                      "tts-providers"]}
        if path == "/templates":
            return 200, {"templates": [
                {"name": name, "title": tpl["name"],
                 "runtime_seconds": tpl["runtime_seconds"]}
                for name, tpl in sorted(TEMPLATES.items())]}
        if is_template_detail:
            name = path.rsplit("/", 1)[1]
            try:
                tpl = get_template(name)
            except KeyError as exc:
                return _error(404, "not_found", exc.args[0])
            return 200, {"name": name.lower(), "title": tpl["name"],
                         "runtime_seconds": tpl["runtime_seconds"],
                         "beats": [list(b) for b in tpl["beats"]],
                         "voice_cast": tpl["voice_cast"],
                         "caption_question": tpl["caption_question"],
                         "markdown": template_markdown(name)}
        registry = default_registry()
        return 200, {"providers": [
            {"name": name,
             "voices": [vars(v) for v in registry.get(name).list_voices()],
             "health": registry.get(name).health()}
            for name in registry.names()]}

    if len(body) > max_body_bytes:
        return _error(413, "body_too_large",
                      f"request body over {max_body_bytes} bytes")
    if not body.strip():
        return _error(400, "invalid_json", "request body is empty; "
                      "send a JSON object")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return _error(400, "invalid_json", f"invalid JSON body: {exc}")
    if not isinstance(payload, dict):
        return _error(400, "invalid_body", "JSON body must be an object")

    try:
        if path == "/viral-score" and "hook" in payload \
                and "script" not in payload and "lines" not in payload:
            if not isinstance(payload["hook"], str):
                return _error(400, "invalid_hook", "hook must be a string")
            return 200, {"hook": score_hook(payload["hook"])}
        if path == "/render-command":
            kwargs = {k: payload[k] for k in
                      ("video", "voice", "subtitles", "background",
                       "width", "height") if k in payload}
            kwargs.setdefault("output", payload.get("output", "reel.mp4"))
            for required in ("video", "voice", "subtitles"):
                if required not in kwargs:
                    return _error(400, "missing_field",
                                  f"{required} is required")
            return 200, {"argv": build_render_command(**kwargs),
                         "command": render_command_string(**kwargs)}

        script = _extract_script(payload)
        problems = script.validate()
        if path == "/parse":
            estimate_timings(script)
            return 200, {"title": script.title, "language": script.language,
                         "speakers": script.speakers, "scenes": script.scenes,
                         "lines": len(script.lines),
                         "runtime_seconds": round(total_duration(script), 1),
                         "valid": not problems, "problems": problems,
                         "warnings": script.warnings()}
        if problems:
            return _error(422, "invalid_script", "script is invalid",
                          problems=problems)
        if path == "/subtitles":
            fmt = payload.get("format", "ass")
            if not isinstance(fmt, str) or fmt.lower() not in _SUBTITLE_FORMATS:
                return _error(400, "invalid_format",
                              "format must be 'srt', 'ass' or 'vtt'")
            fmt = fmt.lower()
            return 200, {"format": fmt,
                         "content": _SUBTITLE_FORMATS[fmt](script)}
        if path == "/shots":
            return 200, {"shots": build_shot_list(script),
                         "markdown": shot_list_markdown(script)}
        if path == "/viral-score":
            return 200, score_script(script)
        if path == "/captions":
            genre = payload.get("genre", "")
            if not isinstance(genre, str):
                return _error(400, "invalid_genre", "genre must be a string")
            return 200, generate_caption(script, genre)
    except (ValueError, TypeError, KeyError) as exc:
        message = exc.args[0] if exc.args else str(exc)
        return _error(400, "bad_request", str(message))
    return _error(404, "not_found", f"no route for {method} {path}")


class ReelForgeHandler(BaseHTTPRequestHandler):
    server_version = f"ReelForge/{__version__}"
    sys_version = ""  # do not advertise the Python version
    timeout = 30
    max_body_bytes = DEFAULT_MAX_BODY_BYTES
    web_dir = WEB_DIR

    def log_message(self, format, *args):  # route through logging
        logger.debug("%s - %s", self.address_string(), format % args)

    def _send(self, status: int, data: bytes, content_type: str,
              extra_headers: dict | None = None) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Methods",
                             "GET, POST, OPTIONS")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            for name, value in (extra_headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            logger.debug("client disconnected during response")

    def _json(self, status: int, payload: dict) -> None:
        logger.info("%s %s -> %s", self.command, self.path, status)
        extra = {}
        if status == 405 and payload.get("allow"):
            extra["Allow"] = payload["allow"]
        self._send(status, json.dumps(payload, ensure_ascii=False).encode(),
                   "application/json; charset=utf-8", extra)

    def do_OPTIONS(self):  # CORS preflight for the web demo
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        known = path in _STATIC or path in _GET_ROUTES \
            or path in _POST_ROUTES or path.startswith("/templates/")
        if not known:
            return self._json(*_error(404, "not_found",
                                      f"no route for OPTIONS {path}"))
        self._send(204, b"", "text/plain")

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in _STATIC:
            filename, ctype = _STATIC[path]
            file = Path(self.web_dir) / filename
            if file.is_file():
                csp = ("default-src 'self'; script-src 'self'; "
                       "style-src 'self'; img-src 'self' data:; "
                       "connect-src 'self' http: https:; "
                       "base-uri 'none'; frame-ancestors 'none'")
                return self._send(200, file.read_bytes(), ctype,
                                  {"Content-Security-Policy": csp})
        status, payload = handle_request("GET", self.path)
        self._json(status, payload)

    def do_POST(self):
        if self.headers.get("Transfer-Encoding"):
            return self._json(*_error(
                400, "unsupported_transfer_encoding",
                "chunked request bodies are not supported; "
                "send Content-Length"))
        content_type = (self.headers.get("Content-Type") or "") \
            .split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            return self._json(*_error(
                415, "unsupported_media_type",
                "Content-Type must be application/json"))
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length) if raw_length is not None else 0
        except ValueError:
            return self._json(*_error(400, "invalid_content_length",
                                      "Content-Length must be an integer"))
        if length < 0:
            return self._json(*_error(400, "invalid_content_length",
                                      "Content-Length must not be negative"))
        if length > self.max_body_bytes:
            return self._json(*_error(
                413, "body_too_large",
                f"request body over {self.max_body_bytes} bytes"))
        body = self.rfile.read(length) if length else b""
        status, payload = handle_request(
            "POST", self.path, body, max_body_bytes=self.max_body_bytes)
        self._json(status, payload)

    def _method_not_allowed(self):
        status, payload = handle_request(self.command, self.path)
        self._json(status, payload)

    do_PUT = do_DELETE = do_PATCH = _method_not_allowed

    def do_HEAD(self):
        self.do_GET()  # _send suppresses the body for HEAD


def make_server(host: str = "127.0.0.1", port: int = 8000,
                max_body_bytes: int = DEFAULT_MAX_BODY_BYTES,
                web_dir: Path | None = None) -> ThreadingHTTPServer:
    handler = type("BoundReelForgeHandler", (ReelForgeHandler,), {
        "max_body_bytes": max_body_bytes,
        "web_dir": web_dir or WEB_DIR,
    })
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server


def serve(host: str | None = None, port: int | None = None) -> None:
    settings = load_settings(host=host, port=port)
    setup_logging(settings.log_level)
    server = make_server(settings.host, settings.port,
                         max_body_bytes=settings.max_body_bytes,
                         web_dir=settings.web_dir)
    bound_host, bound_port = server.server_address[:2]
    print(f"ReelForge API on http://{bound_host}:{bound_port} "
          f"(web demo at /, health at /health) — Ctrl+C to stop")
    logger.info("listening on %s:%s (max body %s bytes)",
                bound_host, bound_port, settings.max_body_bytes)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("shutting down")
        server.shutdown()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(prog="reelforge-api")
    parser.add_argument("--host", default=None,
                        help="default: REELFORGE_HOST or 127.0.0.1")
    parser.add_argument("--port", type=int, default=None,
                        help="default: REELFORGE_PORT or 8000")
    args = parser.parse_args()
    serve(args.host, args.port)
