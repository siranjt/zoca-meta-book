"""Zoca Meta Book core: Meta spend + warehouse leads -> funnel, booking journey, reasons. Used by the api/*.py functions."""
import datetime as dt, json, os
from collections import Counter

from . import leads as leads_mod, meta as meta_mod, store

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json")))
SEED = os.path.join(HERE, "seed", "meta")


def _now():
    return dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


STATUS = {  # Raft state -> (label, group)
    "APPOINTMENT_BOOKED": ("Appointment booked", "booked"), "BOOKED": ("Booked", "booked"),
    "BOOKING_DONE": ("Booked", "booked"), "APPOINTMENT_KEPT": ("Showed up", "booked"),
    "UNRESPONSIVE": ("No reply after follow-ups", "lost"), "CLIENT_NO_RESPONSE": ("No reply", "lost"),
    "DORMANT": ("Went quiet", "lost"), "NOT_INTERESTED": ("Not interested", "lost"),
    "CLIENT_DECLINED": ("Declined", "lost"), "DO_NOT_CONTACT": ("Asked not to be contacted", "lost"),
    "CLIENT_COMPLAINT": ("Complaint", "lost"), "SPAM": ("Spam", "lost"),
    "GENERAL_INQUIRY": ("Asked a question, did not book", "open"), "INQUIRY_HANDLED": ("Question answered, no booking", "open"),
    "BOOKING_REQUESTED": ("Asked to book, not confirmed", "open"), "BOOKING_INTENT": ("Wants to book", "open"),
    "CHECKOUT_LINK_SENT": ("Card link sent, not confirmed", "open"), "ACTIVE_CONVERSATION": ("Conversation in progress", "open"),
    "AWAITING_FIRST_RESPONSE": ("Waiting for first reply", "open"), "HUMAN_HANDOVER": ("Handed to the studio", "open"),
    "DROP_CART_ITEM_ADDED": ("Left during booking", "lost"), "DROP_LEAD_SP_GENERATED": ("Left during booking", "lost"),
    "DROP_SLOT_BLOCKED": ("Slot unavailable", "lost"), "CALL_DISCONNECTED": ("Call dropped", "lost"),
    "APPOINTMENT_CANCELLED": ("Cancelled", "lost"), "WAITLISTED": ("Waitlisted", "open"),
}
REASON_CODES = {"no_response_transition": "No reply after the follow-up messages",
                "dropoff_booked": "Booked after leaving the booking page"}


def status_of(lead):
    if lead.get("booked"):
        return ("Booked", "booked")
    st = lead.get("raft_state")
    if st in STATUS:
        return STATUS[st]
    if st:
        return (st.replace("_", " ").capitalize(), "open")
    return ("No conversation yet", "open")


def summary_text(raw):
    if not raw:
        return None
    try:
        v = json.loads(raw) if isinstance(raw, str) and raw.strip().startswith("{") else raw
        if isinstance(v, dict):
            msgs = v.get("messages") or []
            return " ".join(m for m in msgs if isinstance(m, str)) or None
    except ValueError:
        pass
    return str(raw)


def dedupe(labels):
    return [l for i, l in enumerate(labels) if i == 0 or l != labels[i - 1]]


def reason_of(lead):
    r = lead.get("raft_reason")
    if r in REASON_CODES:
        return REASON_CODES[r]
    if r and "_" in r and " " not in r:
        return r.replace("_", " ").capitalize()
    return r or summary_text(lead.get("conversation_summary"))


# ---------- data loading ----------

def load_meta(key):
    m = store.get("meta/" + key)
    if m:
        return m
    p = os.path.join(SEED, key + ".json")
    return json.load(open(p)) if os.path.exists(p) else dict(source="none", daily=[], campaigns=[], periods=[])


def load_leads(key):
    return store.get("leads/" + key) or {"pulled_at": None, "rows": []}


def status():
    return store.get("status") or {"last_refresh": None, "errors": {}}


def client_cfg(key):
    return next((c for c in CFG["clients"] if c["key"] == key), None)


def refresh(only=None):
    """Pull leads (Metabase) and, with a token, Meta for every client. Errors are recorded per source, never raised."""
    st = status()
    errors = dict(st.get("errors") or {})
    for c in CFG["clients"]:
        if only and c["key"] != only:
            continue
        try:
            store.put("leads/" + c["key"], {"pulled_at": _now(), "rows": leads_mod.fetch(c)})
            errors.pop(c["key"] + ":leads", None)
        except Exception as e:
            errors[c["key"] + ":leads"] = str(e)[:300]
        if meta_mod.token():
            try:
                seed = load_meta(c["key"])
                store.put("meta/" + c["key"], meta_mod.fetch(c, seed))
                errors.pop(c["key"] + ":meta", None)
            except Exception as e:
                errors[c["key"] + ":meta"] = str(e)[:300]
    st = {"last_refresh": _now(), "errors": errors}
    store.put("status", st)
    return st


# ---------- range maths ----------

def parse_range(qs, client=None):
    preset = (qs.get("range") or ["all"])[0]
    today = dt.date.today()
    if preset == "custom":
        a = dt.date.fromisoformat(qs["from"][0]); b = dt.date.fromisoformat(qs["to"][0])
    elif preset == "7d":
        a, b = today - dt.timedelta(days=7), today - dt.timedelta(days=1)
    elif preset == "30d":
        a, b = today - dt.timedelta(days=30), today - dt.timedelta(days=1)
    elif preset == "month":
        a, b = today.replace(day=1), today
    else:
        preset, a, b = "all", dt.date(2026, 1, 1), today
    return preset, a, b


def meta_in_range(m, preset, a, b):
    """Return (rows per campaign, coverage note). Never splits a period total it cannot split."""
    camps = {c["id"]: c for c in m.get("campaigns", [])}
    if m.get("daily"):
        agg = {}
        for r in m["daily"]:
            d = dt.date.fromisoformat(r["date"])
            if a <= d <= b:
                x = agg.setdefault(r["campaign_id"], dict(spend=0, results=0, impressions=0, link_clicks=0, landing_page_views=0))
                for k in x:
                    x[k] += r.get(k) or 0
        return agg, camps, None
    for p in m.get("periods", []):
        if p.get("preset") == preset:
            return {r["campaign_id"]: r for r in p["rows"]}, camps, f'{p["start"]} to {p["end"]}'
    full = [p for p in m.get("periods", []) if a <= dt.date.fromisoformat(p["start"]) and dt.date.fromisoformat(p["end"]) <= b]
    if full:
        p = full[0]
        return {r["campaign_id"]: r for r in p["rows"]}, camps, f'{p["start"]} to {p["end"]}'
    over = [p for p in m.get("periods", []) if not (dt.date.fromisoformat(p["end"]) < a or dt.date.fromisoformat(p["start"]) > b)]
    if over:
        return {}, camps, "not_split"
    return {}, camps, None


def is_lead_type(rt):
    return bool(rt) and "lead" in rt.lower()


def service_of(c, x):
    """Which service line (config 'services') a lead belongs to: utm_campaign / page URL path markers, else the default line.
    Never match on the bare word 'lash' in a URL: every Deka URL is dekalash.com."""
    lines = c.get("services") or []
    hay = ((x.get("utm_campaign") or "") + " " + (x.get("page_url") or "")).lower()
    for ln in lines:
        if any(m in hay for m in ln.get("match", [])):
            return ln["name"]
    return next((ln["name"] for ln in lines if ln.get("default")), None)


def services_view(c, agg, camps, plist):
    out = []
    for ln in c.get("services") or []:
        ids = set(ln.get("campaign_ids", []))
        rs = [r for cid, r in agg.items() if cid in ids]
        spend = round(sum(r.get("spend") or 0 for r in rs), 2)
        meta_leads = sum((r.get("results") or 0) for cid, r in agg.items()
                         if cid in ids and is_lead_type((camps.get(cid) or {}).get("result_type")))
        g = [p for p in plist if p.get("line") == ln["name"]]
        booked = [p for p in g if p["booked"]]
        out.append(dict(name=ln["name"], spend=spend, link_clicks=sum(r.get("link_clicks") or 0 for r in rs),
                        landing_page_views=sum(r.get("landing_page_views") or 0 for r in rs), meta_leads=meta_leads,
                        real_leads=len(g), booked=len(booked), booked_names=[p["name"] for p in booked],
                        cost_per_real_lead=round(spend / len(g), 2) if g and spend else None,
                        cost_per_booking=round(spend / len(booked), 2) if booked and spend else None,
                        lead_to_booking=round(100 * len(booked) / len(g), 1) if g else None,
                        journey=[dict(key=k, label=lab, reached=sum(1 for p in g if p["step"] >= i))
                                 for i, (k, lab) in enumerate(leads_mod.STEPS)]))
    return out


def client_view(c, preset, a, b, with_leads=False):
    m = load_meta(c["key"])
    agg, camps, coverage = meta_in_range(m, preset, a, b)
    spend = round(sum(r.get("spend") or 0 for r in agg.values()), 2)
    meta_leads = sum((r.get("results") or 0) for cid, r in agg.items() if is_lead_type((camps.get(cid) or {}).get("result_type")))
    campaigns = []
    for cid, r in sorted(agg.items(), key=lambda kv: -(kv[1].get("spend") or 0)):
        cm = camps.get(cid, {})
        res = r.get("results") if is_lead_type(cm.get("result_type")) else None
        campaigns.append(dict(id=cid, name=cm.get("name", cid), status=cm.get("status"), result_type=cm.get("result_type"),
                              start=cm.get("start"), stop=cm.get("stop"), spend=round(r.get("spend") or 0, 2), meta_leads=res,
                              impressions=r.get("impressions"), reach=r.get("reach"), link_clicks=r.get("link_clicks"),
                              cost_per_meta_lead=round(r["spend"] / res, 2) if res else None))
    L = load_leads(c["key"])
    rows = []
    for x in L["rows"]:
        d = dt.date.fromisoformat(str(x["created_at"])[:10])
        if a <= d <= b:
            rows.append(x)
    zoca = [x for x in rows if x["attribution"] == "zoca"]
    people = {}
    for x in sorted(zoca, key=lambda x: str(x["created_at"])):
        k = x.get("client_id") or x["lead_id"]
        p = people.setdefault(k, dict(x, enquiries=0, state_path=[], awaiting_payment=False))
        p["enquiries"] += 1
        p["state_path"] = p["state_path"] + [s for s in (x.get("state_path") or []) if s not in p["state_path"]]
        p["awaiting_payment"] = p["awaiting_payment"] or bool(x.get("awaiting_payment"))
        if x.get("booked"):
            p.update(booked=True, booked_at=x.get("booked_at"), booking_source=x.get("booking_source"))
        if str(x.get("raft_updated") or "") > str(p.get("raft_updated") or ""):
            p.update(raft_state=x.get("raft_state"), raft_reason=x.get("raft_reason"), raft_updated=x.get("raft_updated"))
    plist = []
    for p in people.values():
        label, group = status_of(p)
        step = leads_mod.furthest_step(p)
        nxt = leads_mod.STEPS[step + 1][1] if step + 1 < len(leads_mod.STEPS) else None
        plist.append(dict(id=p.get("client_id") or p["lead_id"], name=p.get("lead_name") or "Name not given",
                          step=step, step_label=leads_mod.STEPS[step][1], stopped_before=None if p.get("booked") else nxt,
                          journey=dedupe([STATUS.get(s, (s.replace("_", " ").capitalize(),))[0] for s in p["state_path"]]),
                          date=str(p["created_at"])[:10], campaign=p.get("utm_campaign"), source=p.get("utm_source"),
                          service=p.get("service"), status=label, group=group, reason=reason_of(p),
                          summary=summary_text(p.get("conversation_summary")), booked=bool(p.get("booked")),
                          booked_at=str(p.get("booked_at") or "")[:10] or None, booking_source=p.get("booking_source"),
                          enquiries=p["enquiries"], entity_id=p.get("entity_id"), line=service_of(c, p)))
    plist.sort(key=lambda p: p["date"], reverse=True)
    booked = sum(1 for p in plist if p["booked"])
    real = len(plist)
    why = Counter(p["status"] for p in plist if not p["booked"]).most_common()
    steps = [dict(key=k, label=lab, reached=sum(1 for p in plist if p["step"] >= i),
                  stopped_here=sum(1 for p in plist if p["step"] == i and not p["booked"]))
             for i, (k, lab) in enumerate(leads_mod.STEPS)]
    unconfirmed = len({x.get("client_id") or x["lead_id"] for x in rows if x["attribution"] == "fbclid_only"})
    has_spend_ever = bool(m.get("daily") or m.get("periods"))
    # Running = actually delivering: spend in the last 2 days (Meta daily rows). An ACTIVE campaign whose ad sets ran out
    # of budget or passed their end date still reads ACTIVE in Meta, so status alone is not enough (Deka, 18 Nov - 1 Dec 2026).
    import datetime as _dt
    _recent = (_dt.date.today() - _dt.timedelta(days=2)).isoformat()
    delivering = any(r.get("date", "") >= _recent and float(r.get("spend") or 0) > 0 for r in (m.get("daily") or []))
    state = ("Not started" if not has_spend_ever else "Running" if delivering else "Paused")
    out = dict(key=c["key"], name=c["name"], city=c.get("city"), ad_account_id=c["ad_account_id"], state=state,
               meta_source=m.get("source"), meta_pulled_at=m.get("pulled_at"), leads_pulled_at=L.get("pulled_at"),
               meta_note=c.get("meta_note"), coverage=coverage, payment_method=m.get("payment_method", True),
               spend=spend, meta_leads=meta_leads, real_leads=real, booked=booked, unconfirmed_leads=unconfirmed,
               cost_per_real_lead=round(spend / real, 2) if real and spend else None,
               cost_per_booking=round(spend / booked, 2) if booked and spend else None,
               lead_to_booking=round(100 * booked / real, 1) if real else None,
               why_not_booked=[dict(status=s, count=n) for s, n in why], journey=steps, campaigns=campaigns,
               open_leads=sum(1 for p in plist if p["group"] == "open" and not p["booked"]),
               biggest_leak=max(steps[:-1], key=lambda s: s["stopped_here"]) if real else None,
               first_day=c.get("since"), services=services_view(c, agg, camps, plist))
    if with_leads:
        out["leads"] = plist
    return out


def book(qs):
    preset, a, b = parse_range(qs)
    clients = [client_view(c, preset, a, b) for c in CFG["clients"]]
    S = lambda k: sum((x.get(k) or 0) for x in clients)
    spend = round(S("spend"), 2)
    tot = dict(spend=spend, meta_leads=S("meta_leads"), real_leads=S("real_leads"), booked=S("booked"))
    tot["cost_per_booking"] = round(spend / tot["booked"], 2) if tot["booked"] else None
    tot["lead_to_booking"] = round(100 * tot["booked"] / tot["real_leads"], 1) if tot["real_leads"] else None
    return dict(range=dict(preset=preset, start=a.isoformat(), end=b.isoformat()), totals=tot, clients=clients,
                status=dict(status(), refreshing=False, meta_token=bool(meta_mod.token()), storage=store.backend()))
