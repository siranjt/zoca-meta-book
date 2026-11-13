"""Key-value storage. On Vercel: Upstash Redis over REST (env KV_REST_API_URL + KV_REST_API_TOKEN, or the
UPSTASH_REDIS_REST_URL / UPSTASH_REDIS_REST_TOKEN pair). Locally: JSON files in ./.data/."""
import json, os, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOCAL = os.path.join(ROOT, ".data")
PREFIX = "metabook:"


def _redis():
    url = os.environ.get("KV_REST_API_URL") or os.environ.get("UPSTASH_REDIS_REST_URL")
    tok = os.environ.get("KV_REST_API_TOKEN") or os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    return (url.rstrip("/"), tok) if url and tok else (None, None)


def _cmd(*args):
    url, tok = _redis()
    req = urllib.request.Request(url, data=json.dumps(list(args)).encode(),
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Redis HTTP {e.code}: {e.read()[:200]!r}")
    if "error" in r:
        raise RuntimeError("Redis: " + str(r["error"]))
    return r.get("result")


def get(key, default=None):
    url, _ = _redis()
    if url:
        raw = _cmd("GET", PREFIX + key)
        return json.loads(raw) if raw else default
    p = os.path.join(LOCAL, key.replace("/", "_") + ".json")
    return json.load(open(p)) if os.path.exists(p) else default


def put(key, obj):
    raw = json.dumps(obj, default=str)
    url, _ = _redis()
    if url:
        _cmd("SET", PREFIX + key, raw)
        return
    os.makedirs(LOCAL, exist_ok=True)
    open(os.path.join(LOCAL, key.replace("/", "_") + ".json"), "w").write(raw)


def backend():
    return "redis" if _redis()[0] else "local files"
