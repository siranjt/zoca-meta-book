"""Setup check: which settings are present (never their values) and where data is stored."""
import os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import core, store, web


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        env = {k: bool(os.environ.get(k)) for k in
               ("METABASE_API_KEY", "META_ACCESS_TOKEN", "CRON_SECRET", "DASHBOARD_PASSWORD")}
        env["redis"] = store.backend() == "redis"
        web.send(self, {"settings_present": env, "storage": store.backend(), "status": core.status()})
