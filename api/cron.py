"""Daily refresh, called by Vercel Cron (vercel.json). Vercel sends 'Authorization: Bearer <CRON_SECRET>'."""
import os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import core, web


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        secret = os.environ.get("CRON_SECRET")
        if not secret or self.headers.get("Authorization") != "Bearer " + secret:
            return web.send(self, {"error": "unauthorized"}, 401)
        try:
            only = (web.qs(self).get("client") or [None])[0]
            web.send(self, {"ok": True, "status": core.refresh(only)})
        except Exception as e:
            web.fail(self, e)
