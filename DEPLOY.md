# Zoca Meta Book: deployment guide (GitHub + Vercel)

**For:** the Claude (or person) deploying this from Zoca's company GitHub and Vercel accounts.
**Owner:** Nikita Singh (nikita.s@zoca.com), Senior Growth Manager. Ask her for anything marked 🔑.
**Time needed:** about 30 minutes, plus about 15 minutes for the optional Meta token (section 6).

Read sections 1 and 2 before you touch anything. Then follow section 4 in order and tick every box in section 5.

---

## 1. What this is

An internal web dashboard of every Meta (Facebook / Instagram) ad account Nikita runs. It answers
"which account needs me today?" and, for each client, shows:

- **Funnel:** Meta spend → Meta-reported leads → real leads (actual people in the inbox) → confirmed bookings,
  with cost per lead, cost per booking and lead-to-booking %.
- **Where bookings stopped:** each lead's furthest step in the booking journey
  (opened the booking page → picked a service → picked a time slot → replied to Ava → ready to book →
  card link sent → booked), with a count of who stopped at each step.
- **Why they did not book:** each unbooked lead's latest Raft status (Unresponsive, Not interested, and so on),
  ranked by count, plus Ava's own one-line reason and the conversation summary.
- **Every lead by name,** clickable, with a link to the Raft inbox.
- **Date picker:** Since start (default), This month, Last 30 days, Last 7 days, Custom.

Clients (as of 13 Nov 2026): Gilluxe Aesthetics, Deka+ Washington, PRP Hair Loss, Lotus Medspa,
Loosen Up Bodywork, Lash Envy. The list lives in `api/_lib/config.json`.

**Audience: Zoca staff only.** It shows every client side by side, including lead names. Never share the link
or password with a client.

### Where the data comes from

| Data | Source | How |
|---|---|---|
| Leads, Raft status and reasons, bookings | Zoca analytics warehouse (Metabase, database 2) | `METABASE_API_KEY`, read-only SELECT queries in `api/_lib/leads.py` |
| Meta spend, impressions, clicks, Meta leads, campaign on/off | Meta Marketing API | `META_ACCESS_TOKEN` (system-user token, `ads_read`). **Until it is added, the app shows a snapshot taken on 13 Nov 2026** (`api/_lib/seed/meta/`) |
| Storage of the pulled data | Upstash Redis (Vercel Marketplace) | `KV_REST_API_URL` and `KV_REST_API_TOKEN`, added automatically by the integration |

**Refresh:** automatically every day at **17:00 IST (11:30 UTC)** via Vercel Cron, plus a **Refresh data** button
on the page. A full refresh takes about 15 seconds.

---

## 2. Rules for whoever deploys this

1. **The GitHub repo must be PRIVATE.** It contains client spend figures. Put it in Zoca's org, not a personal account.
2. **Never commit or paste secrets** (Metabase key, Meta token, passwords) into the repo, a PR, an issue, or chat.
   Secrets go only into Vercel → Project → Settings → Environment Variables.
3. **Do not change the numbers logic** (`api/_lib/core.py`, `leads.py`) to "make numbers match". If something
   looks wrong, report it to Nikita with the evidence. The definitions are deliberate (section 7).
4. **Everything is read-only.** The app never writes to Meta, Metabase, or Raft. Do not add anything that does.
5. **Don't publish it more widely than Zoca staff.** No public link without the password, no search indexing,
   no sharing with clients.
6. When finished, send Nikita the message in section 10.

---

## 3. What is in this folder

```
zoca-meta-book/
├── DEPLOY.md              ← this file
├── README.md              ← short summary for the repo page
├── vercel.json            ← function time limits + the daily cron (11:30 UTC = 17:00 IST)
├── middleware.js          ← site-wide password (HTTP Basic Auth) using DASHBOARD_PASSWORD
├── requirements.txt       ← empty on purpose: Python standard library only, nothing to install
├── dev_server.py          ← local preview (python3 dev_server.py), not used by Vercel
├── .gitignore
├── public/
│   └── index.html         ← the whole front end (vanilla JS, no build step)
└── api/                   ← Vercel Python serverless functions
    ├── book.py            ← GET  /api/book?range=…          whole-book view
    ├── client.py          ← GET  /api/client?key=deka&range=… one client, with leads
    ├── refresh.py         ← POST /api/refresh                "Refresh data" button (behind the password)
    ├── cron.py            ← GET  /api/cron                   daily refresh, needs CRON_SECRET
    ├── health.py          ← GET  /api/health                 which settings are present (never their values)
    └── _lib/              ← shared code (folders starting with _ are not routes)
        ├── config.json    ← clients: ad account IDs, warehouse IDs, campaign tags, lead rules
        ├── core.py        ← funnel, journey, reasons, date ranges
        ├── leads.py       ← warehouse SQL (read-only)
        ├── meta.py        ← Meta Graph API fetch (read-only)
        ├── mb.py          ← Metabase client
        ├── store.py       ← Upstash Redis (local files when testing)
        ├── web.py
        └── seed/meta/*.json ← Meta snapshot of 13 Nov 2026, used until META_ACCESS_TOKEN is set
```

Range keys the page uses: `range=all | month | 30d | 7d | custom&from=YYYY-MM-DD&to=YYYY-MM-DD`.

---

## 4. Deploy, step by step

### 4.1 Put the code on GitHub (private)

```bash
cd zoca-meta-book
git init
git add .
git commit -m "Zoca Meta Book: first version"
# Create the repo in Zoca's GitHub org, PRIVATE:
gh repo create <zoca-org>/zoca-meta-book --private --source=. --remote=origin --push
```

Check on GitHub that the repo shows **Private** and that there is **no `.data/` folder and no `.env` file**.

### 4.2 Create the Vercel project

1. Vercel → Zoca team → **Add New… → Project** → import `<zoca-org>/zoca-meta-book`.
2. **Framework Preset: Other.** Root directory `./`. Leave Build Command and Install Command empty.
   Leave Output Directory at its default (Vercel serves `public/`).
3. Do not deploy yet. If Vercel deploys automatically, that's fine: it will show the setup message until 4.4 is done.

### 4.3 Add storage (Upstash Redis)

1. Vercel project → **Storage** tab (or the Marketplace) → **Upstash → Redis** → create a database.
   The free tier is enough. Pick a region near the Vercel functions (for example `iad1` / US East).
2. **Connect it to this project** for Production and Preview.
3. Check Settings → Environment Variables now has **`KV_REST_API_URL`** and **`KV_REST_API_TOKEN`**.
   (`UPSTASH_REDIS_REST_URL` / `UPSTASH_REDIS_REST_TOKEN` also work; the code accepts either pair.)

### 4.4 Add the environment variables

Project → Settings → **Environment Variables**. Add each for **Production** (and Preview if you use previews):

| Name | Value | Notes |
|---|---|---|
| `METABASE_API_KEY` | 🔑 from Nikita | Metabase API key. Nikita pastes it herself; never put it in chat |
| `DASHBOARD_PASSWORD` | 🔑 choose with Nikita | The password staff type to open the site. Any username works |
| `CRON_SECRET` | generate: `openssl rand -hex 32` | Vercel sends it to `/api/cron`; nothing else can trigger the cron |
| `META_ACCESS_TOKEN` | 🔑 optional now, see section 6 | Without it, Meta numbers stay on the 13 Nov snapshot |
| `METABASE_URL` | `https://metabase.zoca.ai` | Optional; that's the default |
| `METABASE_DATABASE_ID` | `2` | Optional; that's the default |

### 4.5 Deploy

Deployments → **Redeploy** (or push a commit). Wait for **Ready**.

### 4.6 Load the data for the first time

The cron first runs at the next 11:30 UTC. Load data now instead:

```bash
curl -s -H "Authorization: Bearer <CRON_SECRET>" https://<your-domain>/api/cron
```

Expect `{"ok": true, "status": {"last_refresh": "...", "errors": {}}}` in about 15 seconds.
If `errors` is not empty, see section 8.

### 4.7 Optional: a nicer address

Settings → Domains → add for example `metabook.zoca.ai` (needs a DNS CNAME on zoca.ai) or keep the `*.vercel.app` one.

---

## 5. Check it works (tick every box)

- [ ] **Password:** open the site in a private/incognito window. A browser password prompt appears.
      Any username plus `DASHBOARD_PASSWORD` gets in; a wrong password is refused.
      (If no prompt appears, the middleware is not running. See section 8, "No password prompt".)
- [ ] **Cron is protected:** `curl -s -o /dev/null -w "%{http_code}" https://<domain>/api/cron` returns **401**.
- [ ] **Settings:** after logging in, open `https://<domain>/api/health`. Expect `METABASE_API_KEY: true`,
      `CRON_SECRET: true`, `DASHBOARD_PASSWORD: true`, `redis: true`, `"storage": "redis"`.
      (`META_ACCESS_TOKEN: false` is fine until section 6.)
- [ ] **Cron is scheduled:** Project → Settings → Cron Jobs lists `/api/cron` at `30 11 * * *`.
- [ ] **Numbers match the 13 Nov baseline.** Open the site, keep **Since start** selected:

  | Where | Expected on 13 Nov 2026 (may grow as new leads arrive) |
  |---|---|
  | Whole book: Spend | **$3,668.26** (Meta snapshot) |
  | Whole book: Real leads / Booked | **40 / 6** |
  | Deka+ Washington: Spend, Meta leads | **$1,287.68**, **60** |
  | Deka+ Washington: Real leads / Booked | **23 / 3** |
  | Deka "Where bookings stopped" (reached) | **23 → 20 → 15 → 14 → 9 → 3 → 3** |
  | Gilluxe Aesthetics: Spend, Real leads / Booked | **$606.17**, **16 / 3** |
  | Loosen Up Bodywork, Lash Envy | "Not started", $0 |

- [ ] **Clicking works:** click Deka in the left list. Click a step in "Where bookings stopped" and the lead table filters.
      Click a lead and a side panel opens with Ava's reason and an "Open the inbox in Raft" button.
- [ ] **Refresh button:** click "Refresh data" at the bottom. It says "Refreshed" within about a minute.
- [ ] **The next day:** after 11:30 UTC, the "Leads pulled" chip at the top shows that day's time.
      Vercel → Logs → filter `/api/cron` shows a 200.

---

## 6. Meta token: makes Meta numbers update daily (recommended)

Without this, spend and Meta leads stay at the 13 Nov snapshot. Leads and bookings still update daily.
With it, the app pulls full daily history for every account, campaign on/off status included.
That also fixes "Deka shows off when it is on".

**Who:** a Business Manager admin of Zoca's Meta business (🔑 ask Nikita who).

1. **business.facebook.com → Business Settings → Users → System users → Add.**
   Name `Zoca Meta Book (read only)`, role **Employee** (not Admin).
2. **Assign assets → Ad accounts:** give **View performance / Read-only** on each of these
   (they must already be shared with Zoca's business):

   | Client | Ad account ID |
   |---|---|
   | Gilluxe Aesthetics | 2456826301411052 |
   | Deka+ Washington (Deka Lash franchise account) | 335591650594993 |
   | PRP Hair Loss | 737553632681101 |
   | Lotus Medspa | 937331482361555 |
   | Loosen Up Bodywork | 1928250108154118 |
   | Lash Envy | 1063765606022770 |

3. **An app for the token:** Business Settings → Accounts → Apps. Use an existing Zoca business app or create one
   (developers.facebook.com → Create app → type **Business**, owned by Zoca's business). It needs the
   **Marketing API** product. Development mode is fine for reading Zoca's own ad accounts.
4. **Generate the token:** System users → `Zoca Meta Book (read only)` → **Generate new token** → pick the app →
   permission **`ads_read` only** → expiry **Never**. Copy it once; Meta won't show it again.
5. Paste it into Vercel as **`META_ACCESS_TOKEN`** (Production) → **Redeploy** → run the curl from 4.6.
6. **Check `/api/health`** shows `META_ACCESS_TOKEN: true` and the refresh returns no `:meta` errors.
7. **Check the Meta numbers against Ads Manager** (same date range, account time zone). See the table below.

### 6.1 How Meta leads are counted (check these after the token is live)

`config.json → lead_action_types` says which Meta action types count as a lead for each client. They were set
from the campaigns' result types on 13 Nov, but **the Graph API version has not been tested yet (no token
existed)**. After the first token refresh, compare "Meta leads" per client against Ads Manager's **Results** column:

| Client | Counted as a lead | Why |
|---|---|---|
| Gilluxe | `offsite_conversion.fb_pixel_custom` (their pixel's custom `lead_event`) + instant forms | Website campaigns optimise on the custom lead_event |
| Deka | `offsite_conversion.custom.1067663492977313` (Lash Offer Lead) and `offsite_conversion.custom.1107646875066396` (Botox Offer Lead) **only** | Deka's pixel is shared by 13 franchise sites; the generic "Lead" event is mostly other studios. `only_listed_campaigns: true` also limits spend to Zoca's two campaigns (the account holds about 337 franchise campaigns) |
| PRP | `offsite_conversion.fb_pixel_custom` (custom `BookNowLead`) + instant forms | |
| Lotus | instant forms (`lead`, `onsite_conversion.lead_grouped`) | Their campaigns used Meta instant forms |

If a client's Meta leads are off, look up the real action types with a Graph API Explorer call
(`act_<id>/insights?fields=actions&date_preset=last_30d&level=campaign`), fix that client's
`lead_action_types`, commit and redeploy. Report the change to Nikita.

---

## 7. Definitions (do not "fix" these; they are deliberate)

- **Real lead** = a distinct person (`client_id`) in `website.booking_enquiries` for the client's location(s)
  whose `utm_campaign` matches the client's Zoca campaign tags or one of its Meta campaign IDs (`config.json`).
  Test leads and status `DUPLICATE` are excluded.
- **Unconfirmed lead** = a Facebook click ID but no Zoca campaign tag. Shown as a note and **left out of totals**,
  because it can't be proven to be from our ads.
- **Booked** = a CONFIRMED FrontDesk booking (`l2b.frontdesk_bookings`), a Mindbody booking
  (`mindbody.bookings`) after the lead, or a booked Raft state. **`AWAITING_PAYMENT` is NOT booked**; it
  counts as "Card link sent".
- **Journey step** = the furthest step proven by the lead's Raft status history (`chatbot.conversation_states_logs`).
- **Meta leads vs real leads differ, especially for Deka** (60 Meta vs 23 real people since 13 Sep). Known causes:
  a shared franchise pixel, two Lead tags per form fill with no deduplication, and view-through attribution on the
  original ad sets. **Real leads from the warehouse are the true count.** The page explains this beside the numbers.
- **Instant-form leads** (old PRP and Lotus campaigns) stay inside Meta and never reach the warehouse, so those
  clients show Meta leads but few or no real leads. That's expected.
- **Date ranges:** "Last 30 / 7 days" end yesterday. Without the Meta token, Deka / PRP / Lotus Meta numbers exist
  only as whole-period totals, so a custom range that cuts through a period shows a "not split by day yet" note
  instead of a made-up split.

---

## 8. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Page says "Setup needed: DASHBOARD_PASSWORD is not set" | Env var missing | Add `DASHBOARD_PASSWORD`, redeploy |
| No password prompt (site opens directly) | Middleware not running | Check Vercel → Deployment → Functions/Middleware lists `middleware`. If Vercel doesn't run root `middleware.js` for this project, use **Settings → Deployment Protection → Vercel Authentication** (Zoca team members only) or Password Protection, and tell Nikita which one you used |
| `/api/health` → `"storage": "local files"` | Redis not connected | Redo 4.3 and make sure the KV variables exist for Production, then redeploy. **Data won't persist without it** |
| `errors` has `…:leads: METABASE_API_KEY is not set` | Env var missing | 4.4, redeploy |
| `…:leads: Metabase HTTP 401/403` | Key wrong or revoked | 🔑 new key from Nikita |
| `…:meta: Meta API 400 … (#100)` or `(#200)` | System user lacks that ad account | Section 6 step 2 for that account |
| `…:meta: Meta API 190` | Token invalid or expired | Generate a new one (section 6 step 4) |
| Cron shows 401 in Logs | `CRON_SECRET` changed or missing | Set it, redeploy |
| Function timeout on `/api/cron` | Very slow warehouse day | Split the cron per client in `vercel.json`: `{"path": "/api/cron?client=deka", "schedule": "30 11 * * *"}` for each key (Hobby plans allow only 2 cron jobs, so use Pro) |
| `ModuleNotFoundError: _lib` | `_lib` not bundled | Keep `includeFiles: "api/_lib/**"` in `vercel.json`; don't rename `api/_lib` |
| A client shows $0 and "Not started" but is spending | Not in `config.json`, or new campaign IDs/tags missing | Add the client or its new campaign IDs/tags (section 9) |

Logs: Vercel → Project → **Logs** (filter by `/api/cron` or `/api/refresh`).

---

## 9. Day-to-day changes

**Add a client:** add an entry in `api/_lib/config.json`:

```json
{"key": "newclient", "name": "Client Name", "city": "City, ST", "ad_account_id": "1234567890",
 "entities": ["<warehouse location entity_id>"], "since": "YYYY-MM-DD",
 "tags": ["zoca-newclient-%"], "campaign_ids": ["<meta campaign id>", "..."],
 "lead_action_types": ["offsite_conversion.fb_pixel_custom", "lead", "onsite_conversion.lead_grouped"],
 "result_label": "Website leads"}
```

- `entities`: the client's location ID(s) in the warehouse (`entities.locations` → `entity_id`). Ask Nikita if unsure.
- `tags`: SQL `ILIKE` patterns for the `utm_campaign` values on the client's ad links (Zoca standard: `zoca-<client>-<service>-<mon><year>`).
- `since`: the first day of Zoca's first campaign. Commit, push, Vercel redeploys, then run the curl from 4.6.

**Change the refresh time:** `vercel.json → crons → schedule` (UTC). 17:00 IST = `30 11 * * *`.
**Change the password:** update `DASHBOARD_PASSWORD`, redeploy, tell staff.
**Local preview:** `export METABASE_API_KEY=… && python3 dev_server.py` → http://127.0.0.1:8916 (no password locally).

---

## 10. Hand back to Nikita

Send Nikita (nikita.s@zoca.com):

> Zoca Meta Book is live at **https://<domain>** (password set in Vercel; ask me if you need it).
> Repo: <zoca-org>/zoca-meta-book (private). Daily refresh at 17:00 IST; first load done at <time>.
> Checks: password ✅, cron protected ✅, storage = redis ✅, baseline numbers ✅ / ❌ (list any differences).
> Meta token: added ✅ / not yet ❌. If added: Meta leads vs Ads Manager per client: <results>.
> Anything I changed from the package: <none / list>.

---

### Why Vercel (and the alternative)

This package targets Vercel because that's Zoca's company setup. The original app is one Python server, so on
Vercel it was split into serverless functions with Redis storage and Vercel Cron. If Vercel ever gets in the way
(function limits, middleware), the same code also runs as a single always-on container on **Google Cloud Run**
(the way Nikita's Midnight Console is hosted) with Google sign-in for zoca.com accounts. Ask Nikita before switching.
