"""The page's "Refresh data" button. The site is public, so refreshes are limited to one per REFRESH_MIN_GAP_S
(default 600 s) to protect the Metabase key; the daily cron is not limited. Runs synchronously."""
import datetime as dt, os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import core, web


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            st = core.status()
            gap = int(os.environ.get("REFRESH_MIN_GAP_S", "600"))
            last = st.get("last_refresh")
            if last and (dt.datetime.utcnow() - dt.datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ")).total_seconds() < gap:
                return web.send(self, {"ok": True, "throttled": True, "status": st})
            only = (web.qs(self).get("client") or [None])[0]
            web.send(self, {"ok": True, "status": core.refresh(only)})
        except Exception as e:
            web.fail(self, e)
