"""Key-value storage. On Vercel: Neon Postgres over its HTTPS SQL endpoint (env DATABASE_URL, or POSTGRES_URL, as added
by the Vercel Neon integration), one row per key in table metabook_kv. Standard library only. Locally: JSON files in ./.data/."""
import json, os, urllib.parse, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOCAL = os.path.join(ROOT, ".data")
TABLE = "metabook_kv"
_ready = False


def _url():
    return (os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or "").strip() or None


def _sql(query, params=()):
    url = _url()
    host = urllib.parse.urlparse(url).hostname
    req = urllib.request.Request(f"https://{host}/sql", data=json.dumps({"query": query, "params": list(params)}).encode(),
                                 headers={"Neon-Connection-String": url, "Content-Type": "application/json"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Neon HTTP {e.code}: {e.read()[:200]!r}")
    return r.get("rows") or []


def _table():
    global _ready
    if not _ready:
        _sql(f"create table if not exists {TABLE} (key text primary key, value text not null, "
             f"updated_at timestamptz not null default now())")
        _ready = True


def get(key, default=None):
    if _url():
        _table()
        rows = _sql(f"select value from {TABLE} where key = $1", [key])
        return json.loads(rows[0]["value"]) if rows else default
    p = os.path.join(LOCAL, key.replace("/", "_") + ".json")
    return json.load(open(p)) if os.path.exists(p) else default


def put(key, obj):
    raw = json.dumps(obj, default=str)
    if _url():
        _table()
        _sql(f"insert into {TABLE} (key, value, updated_at) values ($1, $2, now()) "
             f"on conflict (key) do update set value = excluded.value, updated_at = now()", [key, raw])
        return
    os.makedirs(LOCAL, exist_ok=True)
    open(os.path.join(LOCAL, key.replace("/", "_") + ".json"), "w").write(raw)


def backend():
    return "neon" if _url() else "local files"
