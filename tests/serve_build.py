"""Serve the production bundle on the GitHub Pages project path, without SPA fallback."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "dist"


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        prefix = "/brand-radar"
        if path.startswith(prefix + "/"):
            return super().translate_path(path[len(prefix):])
        return str(ROOT / ".not-found")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)


if __name__ == "__main__":
    if not (ROOT / "index.html").is_file():
        raise SystemExit("Run npm run build first")
    ThreadingHTTPServer(("0.0.0.0", 4173), Handler).serve_forever()
