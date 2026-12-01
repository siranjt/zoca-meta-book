# Zoca Meta Book: runbook

**Who this is for:** Nikita Singh, for changing, testing and shipping the Meta Book without waiting on anyone.

- **Live site:** https://zoca-meta-book.vercel.app (public link, no password; Zoca staff only, never share with clients)
- **Repo:** https://github.com/siranjt/zoca-meta-book (private)
- **Vercel:** team "siranjt's projects", project `zoca-meta-book`

`DEPLOY.md` is the full reference: setup, data definitions (section 7), troubleshooting (section 8) and adding a client (section 9). This file covers the day-to-day loop. Where they disagree, this file is newer (01 Dec 2026).

---

## 1. Who owns what

| Thing | Owner | Notes |
|---|---|---|
| Code, `config.json`, numbers logic | **Nikita** | Push access to the repo (GitHub `nikitas-del`) |
| Deploying | **Nikita** | Vercel role Developer. Pushing to `main` deploys to the live site |
| Environment variables, domains, billing, team members | **Siranjith** (Vercel owner) | Ask him to add or change a secret. Never paste secrets in chat, commits or issues |
| Meta ad-account access for the token | Meta Business Manager admin | See `DEPLOY.md` section 6, step 2 |

---

## 2. Making a change

1. **Get the latest code.**
   ```bash
   cd ~/code/zoca-meta-book && git pull
   ```
2. **Change and test locally.** No install is needed; it uses the Python standard library only.
   ```bash
   export METABASE_API_KEY=...        # your own key; never commit it
   python3 dev_server.py              # http://127.0.0.1:8916
   ```
   Check the client you touched, and at least one client you did not touch, before shipping.
3. **Choose how to ship.**
   - **Small and safe** (a new client in `config.json`, new campaign IDs or tags, wording, layout): commit and push to `main`.
   - **Anything that can move numbers** (`api/_lib/leads.py`, `api/_lib/core.py`, attribution rules, `lead_action_types`): push a **branch** first.
     ```bash
     git checkout -b fix/<short-name>
     git push -u origin fix/<short-name>
     ```
     Vercel builds a **preview URL** for the branch. It's listed on the commit in GitHub and under Vercel → Deployments. Only team members can open it. Compare its numbers with the live site, then merge:
     ```bash
     git checkout main && git merge fix/<short-name> && git push
     ```
4. **Commit as yourself.** Use the git email linked to your GitHub (`nikita.s@zoca.com`). Vercel deploys only commits whose author is on the Vercel team. That's why the 1 Dec push was blocked before you were added.
5. **Wait for the deploy.** It takes about a minute. GitHub shows a green tick on the commit, or Vercel → Deployments shows **Ready**.
6. **Refresh the data.** The site shows numbers pulled by the *old* code until the next refresh. Click **Refresh data** at the bottom of the page, or:
   ```bash
   curl -s -X POST "https://zoca-meta-book.vercel.app/api/refresh?client=<key>"   # omit ?client= for all clients
   ```
   Refresh runs at most once every 10 minutes (`"throttled": true` means wait). The daily automatic refresh is 17:00 IST (11:30 UTC).
7. **Check it.** Open the client on the live site, or:
   ```bash
   curl -s "https://zoca-meta-book.vercel.app/api/client?key=<key>"
   ```
   Look at `real_leads`, `booked`, `cost_per_booking`, `state` and `leads_pulled_at`. `leads_pulled_at` must be after your deploy.

**If a deploy breaks the site:** Vercel → Deployments → the previous **Ready** deployment → **Promote to Production**. Then fix the code on a branch.

---

## 3. Settings (environment variables)

Only Siranjith can change these, in Vercel → Settings → Environment Variables. After any change, the project must be redeployed.

| Name | What it is | If it breaks |
|---|---|---|
| `METABASE_API_KEY` | Warehouse access for leads and bookings. **Currently CAVE's own key** (see section 5) | `…:leads: Metabase HTTP 401/403` |
| `META_ACCESS_TOKEN` | Meta system-user token, `ads_read` | `…:meta: Meta API 190` (expired) or `(#200)` (no access to that ad account) |
| `DATABASE_URL` | Neon Postgres, where pulled data is stored | `/api/health` shows `"storage": "local files"` |
| `CRON_SECRET` | Protects the daily refresh | Cron shows 401 in Vercel Logs |
| `REFRESH_MIN_GAP_S` | Refresh throttle in seconds (default 600) | |

`/api/health` shows which settings are present, never their values.

---

## 4. Rules that still apply

- **Read-only.** The app never writes to Meta, Metabase or Raft. Keep it that way.
- **Don't change the definitions to make numbers match.** They are deliberate (`DEPLOY.md` section 7). If you change one on purpose, say so in the commit message. Example: the Facebook/Instagram referral rule behind `count_social_referrals`, which is on for Deka only (1 Dec 2026).
- **No secrets in the repo.** `.data/` and `.env` must never be committed.
- **Keep queries light.** Every refresh runs warehouse queries through the Metabase key. Use entity-scoped `WHERE` clauses and avoid full-table scans.

---

## 5. Open items (as of 01 Dec 2026)

- **Shared Metabase key.** The app uses CAVE's Metabase key. If a heavy query gets that key revoked, both the Meta Book and CAVE go down. Fix: ask the tech team for a Meta Book key, then ask Siranjith to swap `METABASE_API_KEY`.
- **PRP's Meta numbers don't update.** Meta returns 403 `(#200) Ad account owner has NOT grant ads_read`. The system user needs read access to ad account 737553632681101 (`DEPLOY.md` section 6, step 2). This has been open since 13 Nov 2026.
- **Stale facts in `DEPLOY.md`.** Its "13 Nov baseline" numbers and the "Zoca org" repo instructions describe the first setup. The repo lives under `siranjt` by the owner's decision.

---

## 6. Change log

| Date | Change | By |
|---|---|---|
| 13 Nov 2026 | First deploy | Siranjith |
| 01 Dec 2026 | Deka fix (`dfb93d4`): spend-based Running/Paused, utm in page URL, FB/IG referrals, bookings across studio records. Deka 29 → 38 leads, 4 → 6 booked | Nikita |
| 01 Dec 2026 | Nikita given repo write access and the Vercel Developer role; this runbook added | Siranjith |

Add a row whenever you ship something that changes numbers.
