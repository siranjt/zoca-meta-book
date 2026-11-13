"""The page's "Refresh data" button. Behind the site password (middleware.js). Runs synchronously."""
import os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import core, web


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            only = (web.qs(self).get("client") or [None])[0]
            web.send(self, {"ok": True, "status": core.refresh(only)})
        except Exception as e:
            web.fail(self, e)
