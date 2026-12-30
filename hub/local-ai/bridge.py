"""Local bridge: looks like the llama-server ICM Actuator expects (127.0.0.1:9931), answered by Ollama.

- Starts its own Ollama server on 127.0.0.1:11500. The graphics backend comes from the OLLAMA_LLM_LIBRARY
  user variable if set (MAIN-PC needs cuda_v12; see fix-ollama-gpu.ps1).
- Model: qwen3.5:4b with thinking off. It unloads after 60 seconds of no use.
- Listens on this computer only and refuses requests sent by web pages (any Origin header).

Run:  python bridge.py        Stop: Ctrl+C (or end the python process).
"""
import atexit
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = os.environ.get("LOCAL_AI_MODEL", "qwen3.5:4b")
PORT = 9931
BACKEND = "http://127.0.0.1:11500"
OLLAMA = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _blocked(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        if self.headers.get("Origin") or host not in ("127.0.0.1", "localhost"):
            self._send(403, b'{"error":"local programs only"}')
            return True
        return False

    def do_GET(self) -> None:
        if self._blocked():
            return
        if self.path != "/health":
            return self._send(404, b"{}")
        try:
            OPENER.open(BACKEND + "/api/version", timeout=0.2).close()
            self._send(200, b'{"status":"ok"}')
        except OSError:
            self._send(503, b'{"status":"backend down"}')

    def do_POST(self) -> None:
        if self._blocked():
            return
        if self.path != "/v1/chat/completions":
            return self._send(404, b"{}")
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            payload.update(model=MODEL, reasoning_effort="none", stream=False)
            payload.pop("cache_prompt", None)
            request = urllib.request.Request(
                BACKEND + "/v1/chat/completions", json.dumps(payload).encode(), {"Content-Type": "application/json"}
            )
            with OPENER.open(request, timeout=120) as response:
                self._send(response.status, response.read())
        except urllib.error.HTTPError as exc:
            self._send(exc.code, exc.read())
        except (OSError, ValueError) as exc:
            self._send(502, json.dumps({"error": str(exc)}).encode())

    def log_message(self, *args) -> None:  # keep prompts out of logs
        pass


def main() -> int:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)  # fails fast if a bridge is already running
    env = dict(os.environ, OLLAMA_HOST="127.0.0.1:11500", OLLAMA_KEEP_ALIVE="600s", OLLAMA_MAX_LOADED_MODELS="1")
    backend = subprocess.Popen([OLLAMA, "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    atexit.register(backend.terminate)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
