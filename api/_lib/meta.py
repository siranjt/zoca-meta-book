"""Meta Marketing API (Graph) fetch. READ ONLY: it only calls GET /campaigns and GET /insights.

Needs env META_ACCESS_TOKEN = a Business Manager system-user token with the ads_read permission and the
client ad accounts assigned to that system user. Without it the app shows the seed snapshot (seed/meta/*.json).
"""
import datetime as dt, json, os, urllib.parse, urllib.request, urllib.error

GRAPH = "https://graph.facebook.com/" + os.environ.get("META_GRAPH_VERSION", "v21.0")
# Instant-form leads. Pixel and custom-conversion leads are listed per client in config.json -> lead_action_types,
# because a shared franchise pixel's generic "Lead" event is NOT this client's lead (see DEPLOY.md, Deka).
DEFAULT_LEAD_ACTIONS = ["lead", "onsite_conversion.lead_grouped"]


def token():
    return os.environ.get("META_ACCESS_TOKEN")


def _get(path, params):
    params = dict(params, access_token=token())
    url = f"{GRAPH}/{path}?{urllib.parse.urlencode(params)}"
    out = []
    while url:
        try:
            r = json.load(urllib.request.urlopen(url, timeout=60))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Meta API {e.code}: {e.read()[:300]!r}")
        out += r.get("data", [])
        url = (r.get("paging") or {}).get("next")
    return out


def _count(actions, types):
    return sum(int(float(a["value"])) for a in (actions or []) if a.get("action_type") in types)


def fetch(client, seed=None):
    """Daily campaign-level history since client['since']. Keeps result_type labels from the seed where known."""
    acct = "act_" + client["ad_account_id"]
    until = dt.date.today().isoformat()
    lead_types = set(client.get("lead_action_types") or DEFAULT_LEAD_ACTIONS)
    camps = _get(f"{acct}/campaigns", {"fields": "id,name,effective_status,start_time,stop_time", "limit": 200})
    params = {"level": "campaign", "time_increment": 1, "limit": 500,
              "time_range": json.dumps({"since": client["since"], "until": until}),
              "fields": "campaign_id,spend,impressions,inline_link_clicks,actions"}
    if client.get("only_listed_campaigns"):  # shared franchise accounts: Zoca's campaigns only
        params["filtering"] = json.dumps([{"field": "campaign.id", "operator": "IN", "value": client["campaign_ids"]}])
        camps = [c for c in camps if c["id"] in set(client["campaign_ids"])]
    rows = _get(f"{acct}/insights", params)
    daily = [dict(date=r["date_start"], campaign_id=r["campaign_id"], spend=float(r.get("spend", 0)),
                  impressions=int(r.get("impressions", 0)), link_clicks=int(r.get("inline_link_clicks", 0) or 0),
                  landing_page_views=_count(r.get("actions"), {"landing_page_view"}),
                  results=_count(r.get("actions"), lead_types)) for r in rows]
    known = {c["id"]: c for c in (seed or {}).get("campaigns", [])}
    spent = {r["campaign_id"] for r in daily if r["spend"] > 0}
    campaigns = [dict(id=c["id"], name=c["name"], status=c.get("effective_status"),
                      result_type=(known.get(c["id"]) or {}).get("result_type") or client.get("result_label", "Leads"),
                      start=(c.get("start_time") or "")[:10] or None, stop=(c.get("stop_time") or "")[:10] or None)
                 for c in camps if c["id"] in spent]
    return dict(source="Meta Marketing API", pulled_at=dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                daily=daily, campaigns=campaigns, periods=[])
