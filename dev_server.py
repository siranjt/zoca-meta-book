"""Local test server that mimics Vercel's routing: python3 dev_server.py -> http://127.0.0.1:8916
Reads secrets from the environment (export METABASE_API_KEY=...), stores data in ./.data/. No password locally."""
import importlib.util, os, sys
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
FUNCS = {}
for name in ("book", "client", "refresh", "cron", "health"):
    spec = importlib.util.spec_from_file_location("api_" + name, os.path.join(ROOT, "api", name + ".py"))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); FUNCS["/api/" + name] = mod.handler


class Router(BaseHTTPRequestHandler):
    def _route(self, method):
        path = urlparse(self.path).path
        if path in FUNCS:
            h = FUNCS[path].__new__(FUNCS[path])
            h.__dict__.update(self.__dict__)
            return getattr(FUNCS[path], method)(h) if hasattr(FUNCS[path], method) else self.send_error(405)
        f = os.path.join(ROOT, "public", "index.html" if path in ("/", "") else path.lstrip("/"))
        if os.path.isfile(f):
            body = open(f, "rb").read()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        else:
            self.send_error(404)

    def do_GET(self): self._route("do_GET")
    def do_POST(self): self._route("do_POST")
    def log_message(self, *a): pass


if __name__ == "__main__":
    print("Local preview on http://127.0.0.1:8916")
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", 8916))), Router).serve_forever()
