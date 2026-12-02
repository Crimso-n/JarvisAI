import json
import subprocess
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config, net, voice
from .brain import Brain

PAGE = config.ROOT / "web" / "index.html"


def make_handler(cfg, brain, tts):
    allowed_hosts = {f"127.0.0.1:{cfg.port}", f"localhost:{cfg.port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body=b"", ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj).encode("utf-8"))

        def _trusted(self):
            # Only our own page may call the API: blocks other websites and DNS rebinding.
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin")
            return (host in allowed_hosts and self.headers.get("X-Jarvis") == "1"
                    and origin in (None, f"http://{host}"))

        def do_GET(self):
            if self.headers.get("Host", "") not in allowed_hosts:
                return self._send(403)
            if self.path in ("/", "/index.html"):
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if self.path == "/api/status":
                return self._json(200, {"brain": bool(cfg.groq_key), "voice": tts is not None,
                                        "title": cfg.user_title, "lang": cfg.speech_lang})
            self._send(404)

        def do_POST(self):
            if not self._trusted():
                return self._json(403, {"error": "forbidden"})
            if self.path == "/api/reset":
                brain.reset()
                return self._json(200, {"ok": True})
            length = int(self.headers.get("Content-Length") or 0)
            if length > 20000:
                return self._json(413, {"error": "too long"})
            try:
                text = str(json.loads(self.rfile.read(length) or b"{}").get("text", "")).strip()
            except (ValueError, AttributeError):
                return self._json(400, {"error": "bad json"})
            if not text:
                return self._json(400, {"error": "empty"})
            if self.path == "/api/chat":
                return self._json(200, {"reply": brain.ask(text)})
            if self.path == "/api/tts":
                if tts is None:
                    return self._send(204)
                try:
                    return self._send(200, tts(text), "audio/mpeg")
                except net.ApiError as e:
                    return self._json(502, {"error": f"Fish Audio error {e.status}"})
            self._json(404, {"error": "not found"})

    return Handler


def open_window(url):
    if sys.platform == "win32":
        # Edge app window: Brave and Firefox can't do browser speech recognition.
        subprocess.Popen(["cmd", "/c", "start", "", "msedge", f"--app={url}"], creationflags=0x08000000)
    else:
        webbrowser.open(url)


def main(argv=()):
    cfg = config.load()
    url = f"http://127.0.0.1:{cfg.port}/"
    brain = Brain(cfg)
    tts = (lambda text: voice.speak(text, cfg)) if cfg.fish_key and cfg.fish_voice else None
    try:
        server = ThreadingHTTPServer(("127.0.0.1", cfg.port), make_handler(cfg, brain, tts))
    except OSError:
        print(f"Port {cfg.port} is busy. Jarvis is probably already running; opening its window.")
        open_window(url)
        return
    print("J.A.R.V.I.S. online at", url)
    print("  brain:", f"Groq ({cfg.groq_model})" if cfg.groq_key else "MISSING - add GROQ_API_KEY to .env")
    print("  voice:", "Fish Audio" if tts else "built-in Windows voice (no FISH_API_KEY)")
    print("Close this window to shut Jarvis down.")
    if "--no-browser" not in argv:
        open_window(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
