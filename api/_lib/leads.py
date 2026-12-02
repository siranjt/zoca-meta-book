"""Ad leads per client from the warehouse: who, which campaign, Raft status + reason, and whether they booked."""
from . import mb



def _sql_list(vals):
    return ",".join("'" + str(v).replace("'", "''") + "'" for v in vals) or "''"


def fetch(client):
    """client = {entities:[...], since:'YYYY-MM-DD', tags:['zoca-gilluxe-%',...], campaign_ids:[...]}"""
    ents = _sql_list(client["entities"])
    tags = _sql_list(client.get("tags", []))
    cids = _sql_list(client.get("campaign_ids", []))
    # Nikita's FB/IG rule covers only the client's own studio record(s), never a sister studio's (Deka: Washington, not Wexford)
    soc = client.get("social_referral_entities") or client["entities"]
    social_rule = f"e.entity_id::text in ({_sql_list(soc)})" if client.get("count_social_referrals") else "false"
    sql = f"""
with e as (
  select b.id, b.client_id, b.entity_id, b.created_at, b.status enquiry_status, b.booking_id, b.service,
         b.utm_source, b.utm_medium, b.utm_campaign, b.conversation_summary,
         (coalesce(b.referrer,'') ilike '%fbclid%' or coalesce(b.attributes::text,'') ilike '%fbclid%') has_fbclid,
         (coalesce(b.referrer,'') ~* '(facebook|instagram)\.com') social_ref,
         -- utm tags that were only saved inside the page link (mid-Sep 2026 rows have utm_campaign NULL)
         substring(coalesce(b.attributes->'query'->>'page_url', b.referrer, '') from 'utm_campaign=([^&#]+)') page_utm,
         coalesce(b.attributes->'query'->>'page_url', b.referrer) page_url
  from website.booking_enquiries b
  where b.entity_id in ({ents}) and b.created_at >= '{client["since"]}'
    and coalesce(b.is_test_lead,false) = false and b.status is distinct from 'DUPLICATE'
),
tagged as (
  select e.*,
    case when e.utm_campaign ilike any (array[{tags}]) or e.utm_campaign in ({cids})
              or e.page_utm ilike any (array[{tags}]) or e.page_utm in ({cids}) then 'zoca'
         -- Nikita's rule (1 Dec 2026): client-page leads arriving from Facebook/Instagram with no other source count as ours
         when {social_rule} and e.utm_campaign is null and (e.has_fbclid or e.social_ref) then 'zoca'
         when e.has_fbclid and e.utm_campaign is null then 'fbclid_only' end attribution
  from e
)
select t.id lead_id, t.client_id::text client_id, t.entity_id::text entity_id, t.created_at, t.attribution, t.page_url,
  t.utm_source, t.utm_campaign, t.service, t.enquiry_status, t.conversation_summary,
  nullif(trim(coalesce(c.display_name, concat_ws(' ', c.first_name, c.last_name))),'') lead_name,
  s.state raft_state, s.metadata->>'reason' raft_reason, s.updated_at raft_updated,
  fb.first_booking frontdesk_booked_at, fb.awaiting_payment, mbk.first_booking mindbody_booked_at, hist.path state_path,
  xb.first_booking other_record_booked_at
from tagged t
left join clients.clients c on c.id = t.client_id
left join lateral (select cs.state::text state, cs.metadata, cs.updated_at from chatbot.conversation_states cs
                   where cs.client_id = t.client_id order by cs.updated_at desc limit 1) s on true
left join lateral (select min(f.created_at) filter (where f.status = 'CONFIRMED') first_booking,
                          bool_or(f.status = 'AWAITING_PAYMENT') awaiting_payment
                   from l2b.frontdesk_bookings f
                   where f.client_id = t.client_id and f.created_at >= t.created_at - interval '1 hour') fb on true
left join lateral (select array_agg(l.state::text order by l.created_at) path from chatbot.conversation_states_logs l
                   where l.client_id = t.client_id and l.created_at >= t.created_at - interval '1 hour') hist on true
left join lateral (select min(m.created_at) first_booking from mindbody.bookings m
                   where m.client_id = t.client_id and m.status ilike 'booked%%'
                     and m.created_at >= t.created_at - interval '1 hour') mbk on true
-- same person filed under another of the client's studio records (new client_id per entity): match on full name
left join lateral (select min(b2.created_at) first_booking from website.booking_enquiries b2
                   join clients.clients c2 on c2.id = b2.client_id
                   where b2.entity_id in ({ents}) and b2.client_id <> t.client_id and b2.status = 'BOOKED'
                     and b2.created_at >= t.created_at - interval '1 hour'
                     and lower(trim(concat_ws(' ', c2.first_name, c2.last_name))) = lower(trim(concat_ws(' ', c.first_name, c.last_name)))
                     and trim(coalesce(c.last_name,'')) <> '') xb on true
where t.attribution is not null
order by t.created_at desc
"""
    rows = mb.query(sql.replace("%%", "%"))
    for r in rows:
        booked_at = min([x for x in (r["frontdesk_booked_at"], r["mindbody_booked_at"], r.get("other_record_booked_at")) if x], default=None)
        r["booked"] = bool(booked_at) or r["enquiry_status"] == "BOOKED" or r["raft_state"] in ("APPOINTMENT_BOOKED", "BOOKED", "BOOKING_DONE")
        r["booked_at"] = booked_at
        r["booking_source"] = ("FrontDesk" if r["frontdesk_booked_at"] else "Mindbody" if r["mindbody_booked_at"]
                               else "Booked (other studio record)" if r.get("other_record_booked_at")
                               else "Marked booked" if r["booked"] else None)
        r["state_path"] = [s for s in (r.get("state_path") or []) if s]
    return rows


# The booking journey, in order. Each Raft state marks the furthest step it proves the person reached.
STEPS = [
    ("lead", "Opened the booking page"),
    ("service", "Picked a service"),
    ("slot", "Picked a time slot"),
    ("replied", "Replied to Ava"),
    ("ready", "Ready to book"),
    ("card", "Card link sent"),
    ("booked", "Booked"),
]
STEP_OF_STATE = {
    "DROP_LEAD_SP_GENERATED": "lead", "DROP_CART_ITEM_ADDED": "service", "DROP_SLOT_BLOCKED": "slot",
    "GENERAL_INQUIRY": "replied", "INQUIRY_HANDLED": "replied", "NOT_INTERESTED": "replied", "CLIENT_DECLINED": "replied",
    "CLIENT_COMPLAINT": "replied", "ACTIVE_CONVERSATION": "replied", "HUMAN_HANDOVER": "replied", "DORMANT": "replied",
    "BOOKING_INTENT": "ready", "BOOKING_REQUESTED": "ready", "WAITLISTED": "ready",
    "CHECKOUT_LINK_SENT": "card",
    "APPOINTMENT_BOOKED": "booked", "BOOKED": "booked", "BOOKING_DONE": "booked", "APPOINTMENT_KEPT": "booked",
}
STEP_INDEX = {k: i for i, (k, _) in enumerate(STEPS)}


def furthest_step(lead):
    """Index into STEPS of the furthest step the lead's own history proves. Every lead reached step 0."""
    best = 0
    for s in lead.get("state_path") or []:
        k = STEP_OF_STATE.get(s)
        if k == "booked":  # a booked state that did not stick (no confirmed booking) proves only the card step
            k = "card"
        if k:
            best = max(best, STEP_INDEX[k])
    if lead.get("awaiting_payment"):
        best = max(best, STEP_INDEX["card"])
    if lead.get("booked"):
        best = STEP_INDEX["booked"]
    return best
