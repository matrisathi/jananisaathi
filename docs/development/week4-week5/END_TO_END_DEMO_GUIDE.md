# End-to-end demo guide (Weeks 1–5, synthetic)

**Rules:**
- Synthetic data only.
- A disposable local database only.
- No real messages: the outbox worker runs with an in-process fake provider.

## 1. Set up (local, disposable)
Run from `apps/api`, with Python 3.12 and the venv installed.

1. **Start the local PostgreSQL 16** on `localhost:5433` (e.g. `infra/docker-compose.yml`, or a portable `pg_ctl` with `listen_addresses=localhost`).
2. **Create a throwaway database,** for example `matrisathi_e2e` (`CREATE DATABASE matrisathi_e2e` as the migrator role).
3. **Export a local-only environment** (never the shared database):
   ```
   ENV=development
   DATABASE_URL_MIGRATOR=postgresql+psycopg://matrisathi_migrator:<local dev pw>@localhost:5433/matrisathi_e2e
   DATABASE_URL_APP=postgresql+psycopg://matrisathi_app:<local dev pw>@localhost:5433/matrisathi_e2e
   MATRISATHI_APP_DB_PASSWORD=<local dev pw>
   JWT_SECRET=<any local value>
   COOKIE_SECURE=false
   SEED_PASSWORD=<a fresh value of 12+ characters; never the committed one>
   ```
4. **Migrate and seed:**
   - `python -m alembic upgrade head`, which ends at `2b3c4d5e6f02`;
   - `python -m app.scripts.seed_dev`, which creates coordinator1, doctor1, nurse1, asha1 and admin1. Passwords are never printed.
5. **Run the API:** `python -m uvicorn app.main:app --host 127.0.0.1 --port 8001`.
6. **Optional web app:** in `apps/web`, run `npm run dev` with `VITE_API_BASE=http://127.0.0.1:8001/api/v1`, and allow that origin in `CORS_ALLOWED_ORIGINS`.

## 2. Automated walkthrough (what was actually run)
```
E2E_API=http://127.0.0.1:8001/api/v1 python -m tests.e2e.run_e2e_demo
```
**Result on 2026-11-21: 22/22 steps passed.** The per-step output is in `WEEK5_TEST_EVIDENCE.md` §3.

| Plan step | Script step | What it checks | AT |
|---|---|---|---|
| 1 | 1 | Sign in as synthetic staff | AT01 |
| — | setup | The org admin creates a second facility and a receiving nurse | AT02 |
| 2–3 | 2, 3a–3c | Register a mother (with a server-side draft); duplicate search by phone returns her as her own row; provisional dating awaits a clinician | AT03, D16 |
| 4–5 | 5 | Episode and registration summary readable | AT06 |
| 6–7 | 6–7 | Birth with twins gives two separate child records; a retry with the same key returns the same twins | AT15 |
| 8 | 8 | Mother and twin A discharged separately; twin B untouched; a nurse is refused | AT16 |
| 9 | 9 | Separate maternal and newborn contacts; a missed maternal contact makes one task | F024 |
| 10 | 10 | Transfer of twin B is pending until the named receiving nurse accepts. Then the receiver opens it and the sender cannot | AT18 |
| 11 | 11 | A separate episode has a pregnancy reminder and a mother reminder queued. A loss report pauses the pregnancy message at once. The simulated worker sends only the mother's reminder | AT17 |
| 12 | 12 | The mother's episode is closed; both child records are unaffected | AT19 |
| 13 | 13a–b | Outside vaccine recorded with source, then verified, with no duplicate of the planned dose. A raw measurement carries `interpretation: NONE` | AT19 |
| 14–16 | 14–16 | An offline draft synced twice gives one visit and one measurement | AT20 |
| 17 | 17 | Audit metadata holds no names or notes | AT04 |
| 18 | 18 | Another facility cannot open twin A | AT02 |
| 19 | 19 | No real message: fake provider only | — |

**API log check:**
- No synthetic name and no error appear in the uvicorn log.
- The phone-number search put the number in the **access-log query string** twice. That is a known pre-existing risk (see gaps R-1).

## 3. Manual browser walkthrough (not automated: there is no browser test tooling)
1. Sign in as `nurse1`. Open a mother → **Birth and after** → record twins → open each child page.
2. As `doctor1`: discharge the mother and one twin on different dates (the cards are separate).
3. Plan contacts. Mark the mother's *missed*; on **Today**, the follow-up task appears.
4. As `asha1`, on a twin → **Discharge and events** → *Report a loss*. The pause card shows the counts and the in-flight note.
5. Start a transfer to the second facility. Sign in as the receiving nurse → **Transfers** → *Accept*.
6. Child page → **Child care**: as `doctor1`, approve a plan; as `asha1`, record an outside dose; as `nurse1`, verify it. Add a measurement and a milestone.
7. **Offline:** production build (`npm run build && npm run preview`), open **Field visits** online once, then set DevTools → Network → *Offline*:
   - reload (the app shell loads from the service worker);
   - draft a visit; the state is "Waiting to send".
   - Go back online: the draft is sent automatically; *Send now* again changes nothing.
   - Check: the child shows one completed contact.
8. Sign out with an unsent draft: a warning names the count. After sign-out, IndexedDB `matrisathi-field` has no drafts for that user.
9. **Content:**
   - as `coordinator1`, create a version and record the language review;
   - as `doctor1`, approve and publish; open `/api/v1/public/content/<id>` (200, `max-age=3600`);
   - withdraw: the link returns 410.

Record the date, tester, SHA, and pass/fail for each step.
