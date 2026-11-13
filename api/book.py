import os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import core, web


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            web.send(self, core.book(web.qs(self)))
        except Exception as e:
            web.fail(self, e)
