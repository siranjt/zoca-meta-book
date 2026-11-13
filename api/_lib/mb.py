"""Metabase: native SQL on the analytics warehouse (database 2) with the API key in env METABASE_API_KEY."""
import json, os, urllib.request, urllib.error


def query(sql, timeout=120):
    key = os.environ.get("METABASE_API_KEY")
    if not key:
        raise RuntimeError("METABASE_API_KEY is not set")
    url = os.environ.get("METABASE_URL", "https://metabase.zoca.ai").rstrip("/") + "/api/dataset"
    body = json.dumps({"database": int(os.environ.get("METABASE_DATABASE_ID", "2")), "type": "native",
                       "native": {"query": sql}}).encode()
    req = urllib.request.Request(url, data=body, headers={"X-API-Key": key, "Content-Type": "application/json"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Metabase HTTP {e.code}: {e.read()[:300]!r}")
    if r.get("error"):
        raise RuntimeError("Metabase: " + str(r["error"])[:400])
    cols = [c["name"] for c in r["data"]["cols"]]
    return [dict(zip(cols, row)) for row in r["data"]["rows"]]
