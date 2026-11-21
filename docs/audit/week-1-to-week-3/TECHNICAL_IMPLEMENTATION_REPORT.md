# Technical implementation report

**Audit date:** 2026-11-20. **Code audited:** HEAD `2610823`, plus the uncommitted working tree **[WT]** where noted. Read-only.

## 1. Repository and branch topology

| Ref | SHA | Contains |
|---|---|---|
| `origin/main` (team repo `matrisathi/jananisaathi`, read via `gh api`) | `773fb25` (PR #34, 7 Nov) | Weeks 1–2 (PRs #1–#27), UI polish, Overview, Insights trends endpoint, seed users. One open PR (#35, admin-created accounts). |
| Local `origin/main` ref (not fetched) | `caf397a` | Stale by two PRs (#33, #34) |
| `personal/main` (fork) | `695852b` | `caf397a` + F004/F015/F037/F038 + **Week 3 messaging**. It lacks team PRs #33 and #34. |
| Local `feat/d05-content-w3-messaging` (checked out) | `2610823` | Same content as the fork's `main` |
| Working tree | — | Uncommitted D16 structured registration (backend, client types, libs) |

**Consequence:** the team repo and the fork have diverged.
- Week 3 and the F004–F038 work exist only on the fork.
- Team PRs #33 and #34 exist only on the team repo.
- A merge or reconciliation is required before either can be treated as the baseline.

Git history: 77 commits. 64 are dated 7 Nov 2026 and 5 are dated 8 Nov. There are none after 8 Nov, so the 15 Nov D16 work is uncommitted. "Dev A" and "Dev B" are work lanes in `docs/delivery/progress.md`; the history does not show two separate developers each owning a lane.

## 2. Architecture

A modular monolith, as directed in `CLAUDE.md`.

```mermaid
flowchart LR
  subgraph Browser
    W[React 18 + Vite SPA<br/>apps/web]
  end
  subgraph API["FastAPI app (apps/api/app/main.py)"]
    R[Routers /api/v1/*]
    D[deps: session, CSRF,<br/>facility membership, capabilities]
    S[services: audit, idempotency,<br/>file_store, caregiver_access]
    M[services/messaging:<br/>inbound, outbox, provider]
  end
  subgraph Worker["messaging_worker.py (separate process)"]
    WK[outbox.run_once +<br/>inbound.fetch_pending_media]
  end
  PG[(PostgreSQL 16<br/>migrator role + app role)]
  FS[(Private file store<br/>local disk / Supabase Storage)]
  META[[Meta WhatsApp Cloud API<br/>NOT CONNECTED]]

  W -- cookies + X-MatriSathi-Client --> R
  R --> D --> PG
  R --> S --> PG
  S --> FS
  R --> M --> PG
  META -. signed webhook POST .-> R
  WK --> PG
  WK -. send / media download .-> META
  WK --> FS
```

- **Backend:**
  - Python 3.12, FastAPI, SQLAlchemy 2.0 (sync, psycopg 3), Alembic, pydantic-settings, PyJWT, Argon2 (pwdlib), httpx.
  - Locked by `apps/api/uv.lock`; config in `apps/api/pyproject.toml`.
- **Frontend:** React 18.3.1, react-router 7.18.4, TanStack Query 5, i18next (English plus an empty second locale), Tailwind 4, Vite 5.4.21, vitest 2.1.9, TypeScript 5.6.3.
- **Database:** PostgreSQL 16.4.
  - CI uses a service container. Local options are Docker (`infra/docker-compose.yml`) or, as currently configured in the developer's `apps/api/.env`, a **shared team Supabase project (us-east-1 pooler)**.
- **Hosting:** none deployed. The plan is Render (API), Vercel (web) and Supabase (DB and Storage); see `docs/delivery/staging.md`.

## 3. Backend modules

| Module | Files | Responsibility |
|---|---|---|
| Core | `app/core/config.py`, `db.py`, `deps.py`, `security.py`, `startup_checks.py` | Settings; two engines (app and audit); session and CSRF dependencies; JWT and refresh tokens; refusal of unsafe config outside development |
| Domain | `app/domain/permissions.py`, `transitions.py`, **[WT]** `dating_math.py` | Role → capability table; allowed state transitions; **[WT]** EDD/GA arithmetic |
| Auth | `routers/auth.py` | login, refresh, logout, me |
| People / episodes | `routers/people.py`, `pregnancies.py` | Registration, search, contact verify, episodes |
| Care | `routers/care.py` | Dating, care plans, appointments, tasks |
| Records | `routers/records.py` | Investigations, prescriptions, observations, referrals, local contacts |
| Next step | `routers/next_step.py`, `public.py` | Next action, family reports, birth plan, public urgent help |
| Caregivers | `routers/caregivers.py`, `services/caregiver_access.py` | Staff-managed grants. Patient access is switched off. |
| Files | `routers/files.py`, `services/file_store.py` | Private uploads and downloads |
| Admin | `routers/admin.py` | Org-admin console and audit view **[fork only]** |
| Work / overview | `routers/work.py`, `overview.py` | Workload, handover, facility summary **[fork only]** |
| Messaging | `routers/messaging.py`, `inbox.py`, `webhooks.py`, `services/messaging/*`, `scripts/messaging_worker.py` | Week 3 |
| Registration **[WT]** | `routers/registration.py`, `models/registration.py`, `schemas/registration.py` | D16 structured registration and drafts |
| Scripts | `scripts/seed_dev.py`, `seed_placeholder_template.py`, `setup_messaging_sandbox.py`, `load_approved_content.py`, **[WT]** `seed_registration_demo.py` | Seeds, sandbox setup, approved-content loading via the migrator role |

**API surface:**
- 80 route decorators across 16 router files, all under `/api/v1`, plus `/health`.
- At HEAD, the 69 routes outside `registration.py` [WT] form the committed API.

## 4. Data model

Tables at HEAD (34). **[WT]** adds 14 more for registration.

```mermaid
erDiagram
  organization ||--o{ facility : has
  organization ||--o{ organization_admin : grants
  staff_user ||--o{ staff_membership : has
  facility ||--o{ staff_membership : employs
  facility ||--o{ person : registers
  person ||--o{ contact_method : has
  person ||--o{ pregnancy_episode : mother_of
  person ||--o{ caregiver_grant : subject
  pregnancy_episode ||--o{ episode_dating : dated_by
  pregnancy_episode ||--o| care_plan : follows
  care_plan_template ||--o{ care_plan_template_item : items
  pregnancy_episode ||--o{ appointment : has
  pregnancy_episode ||--o{ care_task : owns
  pregnancy_episode ||--o{ investigation : has
  pregnancy_episode ||--o{ prescription : has
  pregnancy_episode ||--o{ observation : has
  pregnancy_episode ||--o{ referral : has
  pregnancy_episode ||--o| birth_plan : has
  person ||--o| contact_preference : prefers
  organization ||--o{ messaging_channel : owns
  organization ||--o{ message_template : owns
  person ||--o{ outbox_message : receives
  inbound_event ||--o| inbox_item : creates
  inbox_item ||--o| inbound_media : stores
  file_object }o--|| person : about
```

Other tables:
- `audit_event`
- `idempotency_key`
- `refresh_token`
- `login_attempt`
- `local_contact`
- `urgent_help_content`

Design points verified in the migrations and tests:
- **Explicit grants for the app role.**
  - `audit_event` is INSERT/SELECT only.
  - Templates are read-only.
  - Plans, appointments and tasks have no DELETE; files are insert-only.
  - No DDL rights, and no access to `alembic_version`.
- **Optimistic concurrency:** a `version` column on every updatable table, and a 409 `STALE` response.
- **One ACTIVE episode per mother:** a partial unique index.
- **`ck_investigation_review_attributed`:** a report cannot be REVIEWED without a reviewer.
- **`inbound_event` unique `(provider, provider_event_id)`:** the basis of webhook idempotency.

## 5. Request flow and security controls

1. **Session.** The browser sends the httpOnly `access` cookie. `get_current_staff` decodes the JWT and re-checks that the user is not disabled.
2. **Mutations** must carry `X-MatriSathi-Client: web`. A cross-site form cannot set it, and CORS blocks cross-origin scripts from setting it.
3. **Record access.** The handler resolves the record, then calls `require_facility_membership(record.facility_id)`. A denial returns 404 and writes a DENIED audit row.
4. **Clinical actions** additionally check `has_capability(role, …)`, for example `CONFIRM_DATING` and `REVIEW_RESULTS` for doctors.
5. **Audit** is written on a separate engine and committed immediately, so it survives a request rollback.

## 6. Messaging design (Week 3)

```mermaid
sequenceDiagram
  participant Staff as Staff (web)
  participant API as FastAPI
  participant DB as Postgres
  participant W as Worker
  participant Meta as Meta Cloud API (not connected)
  Staff->>API: POST /appointments/{id}/reminders
  API->>DB: enqueue outbox_message (QUEUED) in same txn
  W->>DB: claim due rows FOR UPDATE SKIP LOCKED + lease
  W->>DB: send-time checks → BLOCKED / defer / SENDING (commit)
  W->>Meta: send_template (outside txn)
  alt accepted
    W->>DB: SUBMITTED + provider_message_id
  else transient
    W->>DB: QUEUED, backoff (max 5) → FAILED + call task
  else timeout/5xx
    W->>DB: UNKNOWN + call task (never resent)
  end
  Meta-->>API: POST /webhooks/whatsapp (HMAC)
  API->>DB: inbound_event ON CONFLICT DO NOTHING
  API->>DB: status → DELIVERED/READ/FAILED (forward only) or new inbox_item
  W->>Meta: download pending media → private store
```

Implementation notes found in the code:
- **Inbound identity.** The sender number is matched to people only to route the item to a facility and to honour STOP. It is never used to link automatically (`inbound.people_on_number`).
- **Opt-out.** STOP or UNSUBSCRIBE opts out everyone on the number in that organization. Opting back in needs staff to re-record consent.
- **Templates.** The worker picks the newest approved template for the exact purpose, language and detail level. Placeholders are sendable only when `MESSAGING_ALLOW_PLACEHOLDER_TEMPLATES=true`, which startup checks refuse in `production` but allow in staging.
- **Known design gaps:**
  1. A status callback that arrives before the worker stores `provider_message_id` is marked processed and then ignored.
  2. The async webhook handler calls synchronous DB code, which blocks the event loop under load.
  3. Media download holds row locks for the duration of the HTTP download.
  4. The verify-token comparison is not constant-time (low risk).
  5. `MetaCloudProvider` has no tests.

## 7. Frontend structure

- `src/App.tsx`: router. `/urgent-help/:facilityId` and `/welcome` are public; everything else sits under `SessionRoot` → `AppShell`.
- `src/api/client.ts`: the typed API client. It sends CSRF and `Idempotency-Key`, retries with the same key, and refreshes the session single-flight.
- Pages: `Overview`, `Today`, `FindMother` / `RegisterNewMother` (under `MotherRegister`), `PregnancyView` (tabs: care, records, family, messages), `NextStep`, `BirthPlanPrint`, `UrgentHelp`, `LocalContacts`, `Inbox`, `InboxItem`, `Workload`, `admin/Admin`, and `preview/Insights` and `preview/Children` (**sample data**).
- Components: `components/care/*`, `components/records/*`, `components/messaging/*`, `components/ui/*`.
- State: TanStack Query for server state, `state/session.ts` for the user. The query cache is cleared on user change.
- Role gating: navigation is the same for all roles (`lib/nav.ts`). Actions are gated by `canAt(capability)` in `lib/roles.ts`, and the server enforces the same rules.
- **[WT]** `lib/dating.ts`, `registrationForm.ts` and `registrationReview.ts`, plus `registrationApi` in `client.ts`. **These are not used by any page yet.**

## 8. Integration between the lanes (Dev A API ↔ Dev B UI)

| Backend capability | UI | State |
|---|---|---|
| All committed W1–W3 routes | Matching client functions | Connected. Every client path maps to a router. |
| `POST /facilities/{id}/memberships` (grant to an existing staff user) | `adminApi.grant` defined, never called | **Not connected** |
| `/registrations`, `/registration-drafts`, lab tests, risk status, care assignment **[WT]** | `registrationApi` **[WT]** defined, no page | **Not connected** |
| `/webhooks/whatsapp` | — | No UI expected. No live provider, so the inbox has no real inflow. |
| Patient / caregiver access (`caregiver_access_allowed`) | — | Neither side built (D07) |
| `/overview/trends` (team PR #33) | `Insights` on the team `main` | **Absent from HEAD**: the fork's Insights page still uses sample data |
| W3 schema (`d2b6e8f0a1c3`) | Inbox and Contact preferences | The 14 Nov local run hit `relation "inbox_item" does not exist`, so the DB in use was not migrated |

## 9. Major implementation decisions recorded in the repo

| Decision | Status in repo | Decided by |
|---|---|---|
| D04 auth / runtime | Proposed | — (tech lead pending) |
| D06 WhatsApp provider (Meta Cloud API direct) | Proposed | — (manager pending) |
| D07 patient access (option 3, staff-managed) | "Chosen by the developer", awaiting manager | Developer only |
| D13 one active episode per mother | Decided | Developer; manager "informed" |
| D14 UI dependencies | Approved | Developer |
| D15 single-developer review rule | Proposed | — |
| D16 structured registration (EDD arithmetic, risk status) **[WT]** | "Decided by the developer, 15 Nov", needs doctor sign-off | Developer only |
| D01–D03, D05, D08 (tracker) | Open, per the tracker | — |

Several decisions that the tracker assigns to the manager or doctor have been taken by the developer alone, including D07, D13 and D16. Their reviewers must confirm them.
