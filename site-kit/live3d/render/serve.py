"""Local render server for fallback pictures. Binds to 127.0.0.1 only.

    python3 serve.py --models <folder of .glb> --out <folder for .png> [--shots shots.json] [--port 8791]

Then open http://127.0.0.1:8791/ in a browser: every shot in shots.json is rendered and saved to --out.
"""
import argparse
import base64
import functools
import http.server
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
KIT = HERE.parent  # live3d/ (holds node_modules/three after `npm install`)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, args=None, **k):
        s.args = args
        super().__init__(*a, directory=str(KIT), **k)

    def translate_path(s, path):
        base = path.split("?")[0]
        if base in ("/", "/render.html"):
            return str(HERE / "render.html")
        if base == "/shots.json":
            return str(pathlib.Path(s.args.shots).resolve())
        if base.startswith("/models/"):
            return str(pathlib.Path(s.args.models).resolve() / pathlib.Path(base).name)
        return super().translate_path(path)

    def do_POST(s):
        body = json.loads(s.rfile.read(int(s.headers["Content-Length"])))
        name = pathlib.Path(body["name"]).name  # no folders: files only land in --out
        out = pathlib.Path(s.args.out).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / name).write_bytes(base64.b64decode(body["data"].split(",", 1)[1]))
        s.send_response(204)
        s.end_headers()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--models", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--shots", default=str(HERE / "shots.json"))
    p.add_argument("--port", type=int, default=8791)
    a = p.parse_args()
    print(f"Open http://127.0.0.1:{a.port}/  (Ctrl+C to stop)")
    http.server.ThreadingHTTPServer(("127.0.0.1", a.port), functools.partial(Handler, args=a)).serve_forever()
