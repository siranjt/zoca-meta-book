"""Small helpers shared by the api/*.py Vercel functions."""
import json, os, sys, traceback
from urllib.parse import urlparse, parse_qs


def qs(handler):
    return parse_qs(urlparse(handler.path).query)


def send(handler, obj, code=200):
    body = json.dumps(obj, default=str).encode()
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Robots-Tag", "noindex, nofollow")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def fail(handler, e):
    traceback.print_exc(file=sys.stderr)
    send(handler, {"error": str(e)[:300]}, 500)
