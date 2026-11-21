# Next development recommendation

**Audit date:** 2026-11-20. This is a recommendation only. **No change has been made**, and none should start until the manager approves it.

## 1. Bottom line

**Do not start Week 4 (SG4 birth and postpartum) yet.** The tracker makes W4 depend on "W3 gate accepted", and none of the W1, W2 or W3 gates has been reviewed or accepted.

The code for Weeks 1–3 is largely written and passes its automated tests. What is missing is mostly not code:
- a single canonical repository
- a staging environment
- a live WhatsApp provider
- the manager's and doctor's decisions and reviews

These are also the cheapest items to fix relative to their impact. Adding W4 code on top of a forked, undeployed, unreviewed baseline would compound the risk.

## 2. Recommended order of work

### Step 1: Stabilise the baseline (1–2 days, Dev A lead, Dev B review)
1. **Decide the canonical repository.** Today the team repo `matrisathi/jananisaathi` and the fork `SakshiAwasthi19/matrisathi` diverge. The recommended course:
   - Grant the developer write access to the team repo.
   - Open a PR there with the fork's F004–F038 and W3 commits.
   - Reconcile them with team PRs #33 and #34 (Insights trends, seed users) and decide on open PR #35.
   - Ensure CI is green at one SHA.
2. **Commit or shelve the uncommitted D16 registration work on its own branch.** It is currently at risk of loss. Do **not** merge it until the doctor has signed off on the EDD rule and the risk-status values (D16 / D05 Q10). It touches committed code (`care.py`, `people.py`, `permissions.py`, `models/*`) and must not be mixed into the W3 merge.
3. **Apply branch protection** once D03 and D15 are decided.
4. **Update `docs/status.md`, `progress.md` and `phases.md`** to match the code (W3 is committed; there is a fork). Transcribe the real status into the tracker workbook, which still says "Not started" everywhere.

### Step 2: Fix the defects found in this audit before any demo (Dev A, about 1 day)
These are small, contained changes inside the existing design:
- **P1-1:** restrict `grant_membership`, so an admin cannot self-grant and cross-organization users are rejected. Add tests.
- **P1-2:** scope `organization_audit` to events belonging to the organization, not to actors. Add a cross-org test.
- **P0-5:** make startup checks fail closed. Require `ENV` explicitly, or treat unknown or empty values as non-development. Stop pointing the developer's `development` `.env` at the shared database.
- **P1-7:** handle a delivery callback that arrives before `provider_message_id` is stored. Options: do not mark the event processed when no message matched, or store pending statuses and apply them on submit.
- **P1-5:** add `httpx.MockTransport` unit tests for `MetaCloudProvider`, covering request shape, 429/503/5xx/4xx mapping, timeouts and the media size limit.
- **P2-8:** fix or document the migration downgrade failure.
- **P0-6:** confirm or remove the possibly non-synthetic file in `apps/api/.data/files`.

### Step 3: Stand up synthetic-only staging (Dev A + Dev B, 1–2 days)
Follow `docs/delivery/staging.md` §1–7:
- a separate Supabase project and private bucket
- a Render API service
- a Vercel web app with `VITE_ENV_LABEL=staging`
- the placeholder template seed
- a messaging worker as its own process

Then record the §6 checks. This single step unblocks AT05, the SG1 and SG2 manual scripts, and the eventual SG3 handset tests.

### Step 4: Close the SG1 and SG2 evidence (Dev B executes, Dev A reviews)
- Run `docs/delivery/test-scripts/SG2.md` and the SG1 AT05 steps on staging, filling the Actual columns with the SHA and date.
- Do the browser checks at 360 px and 1280 px for every W2/W3 screen, including Urgent help signed out, with location blocked, on Slow 3G.
- Present them at a Saturday review so the manager can accept or reject W1-* and W2-*.

### Step 5: Make SG3 real (needs the manager first)
1. Manager decides **D06**: provider, monthly budget and consenting staff test numbers. Start Meta business verification immediately, because its lead time is outside the team's control.
2. Doctor answers **M023** (templates and audio). The manager decides **D08** (narrator).
3. Submit the templates to Meta. Configure the staging secrets (names in `docs/delivery/test-scripts/SG3.md` §0).
4. Run SG3.md AT11–AT14 plus the security checks on staff handsets, with evidence captured per the script's rules.

Only after Step 5 can the W3 tasks move from "implemented" to "verified", and the SG3 gate be presented.

### Step 6: Then Week 4
Start W4-A1 (birth / outcome / child model) and W4-A2 (message pause and transfer design) only after the W3 gate is accepted. W4-A2 depends directly on the Week 3 outbox: "pause messages after a reported loss" uses the same send-time checks. Getting the outbox live and verified first is therefore on the critical path.

## 3. Unfinished Week 1–3 work that must not be skipped

| Item | Why it matters |
|---|---|
| Staging deployment (W1-A4, W1-B2) and AT05 | Every later gate is defined "on staging" |
| SG2 manual scripts (W2-B4) | AT06–AT10 are only proven at API level |
| Caregiver / patient access (W2-A2, W2-B3), after D07 | AT28 and P04 are mandatory pilot checks |
| Clinician-approved ANC template and urgent wording (D05) | SG2 pass condition; a placeholder must never reach a real user |
| Live messaging evidence (W3-*) | SG3 pass condition explicitly rejects mocks |
| Browser verification of the inbox (W3-B1) | It has never been rendered with real data |
| Second-developer review | Part of the tracker's definition of "Accepted" |

## 4. Integration problems between the lanes

1. **Repository split** (team repo vs fork). This is the largest integration problem.
2. `adminApi.grant` exists, but there is no UI to add a membership for an existing staff user.
3. **[WT]** The registration API and client are built with **no page**, while the old `RegisterNewMother` flow remains live.
4. Insights on HEAD uses sample data, while the team `main` has a real `/overview/trends` endpoint (#33) that HEAD lacks.
5. The database used for local runs was missing the W3 migration on 14 Nov. Migrations must be part of every environment's release step.
6. The patient-facing next action and caregiver views are not built on either side (D07).

## 5. Decisions needed from the manager, doctor and reviewers

| Who | Decision | Unblocks |
|---|---|---|
| Manager | Canonical repo and write access; D03 / D15 review rule | Step 1, W1-A1 |
| Manager | D06 provider, budget, test numbers; begin Meta verification | SG3 |
| Manager + tech lead | D04 (auth), D07 (confirm or replace the developer's option 3) | W2 acceptance, AT28 |
| Manager | Confirm D13 and D14 (taken by the developer) | Formal record |
| Manager | Whether the shared Supabase DB (US region) may be used at all while D09 is open; confirm the data is synthetic | Privacy |
| Doctor | D05 (ANC template, urgent wording, week rule, observation list) | SG2 |
| Doctor | M008 intake and roles (Q9–12) | Role table |
| Doctor | M023 templates and audio; D16 EDD rule and risk-status values | SG3, D16 merge |
| Manager | D08 narrator; D01 / D02 team and pilot sites | AT14, W4 reviews |

## 6. Safest continuation

- **Merge before building.** One repository, one green SHA, then staging.
- **Fix the two admin authorization defects and the fail-open config before any external demo.**
- **Keep placeholders unmistakable.** The existing "SYNTHETIC PLACEHOLDER" labelling and `MESSAGING_ALLOW_PLACEHOLDER_TEMPLATES` gate are good. Do not relax them to make a demo pass.
- **Do not count simulated messaging as SG3.** The repo's own documents already say this. Keep it that way.
- **Do not redesign.** The architecture (modular monolith, explicit DB grants, outbox with leases, audit-first) is sound for the pilot's scale. The issues found are local fixes and process gaps, not architectural ones.
