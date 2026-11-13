import os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import core, web


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            q = web.qs(self)
            c = core.client_cfg((q.get("key") or [""])[0])
            if not c:
                return web.send(self, {"error": "unknown client"}, 404)
            preset, a, b = core.parse_range(q)
            v = core.client_view(c, preset, a, b, with_leads=True)
            v["range"] = dict(preset=preset, start=a.isoformat(), end=b.isoformat())
            web.send(self, v)
        except Exception as e:
            web.fail(self, e)
