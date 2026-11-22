# Functionality traceability matrix (Weeks 1–5)

_Generated from the campaign's evidence files (`evidence/results_*.json`); synthetic data only; local disposable database `matrisathi_verify`. Not a gate acceptance._

Each row is one functional area as exercised by the live campaign. **Verified via** says which layers produced the evidence. `PASS` means every check in the area passed against the running system; nothing here is PASS from code reading alone.

## Summary by area

| Week | Area | Checks | Result | Status | Verified via | Check IDs |
|---|---|---|---|---|---|---|
| Setup | setup | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | S0-1, S0-2, S0-3, S0-4 |
| Week 1 (SG1) | Staff sign-in, sessions, throttling, sign-out | 13 | PASS 13 | PASS | API (live server) + DB/audit read-back where stated | W1-A01, W1-A02, W1-A02b, W1-A03, W1-A04, W1-A05, W1-A05b, W1-A06, W1-A07, W1-A08, W1-A09, W1-A10, W1-A11 |
| Week 1 (SG1) | Role capabilities (permission table) | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W1-R01, W1-R02, W1-R03, W1-R04 |
| Week 1 (SG1) | Organisation administration: facilities, staff, memberships | 10 | PASS 10 | PASS | API (live server) + DB/audit read-back where stated | W1-M01, W1-M02, W1-M03, W1-M04, W1-M05, W1-M06, W1-M07, W1-M08, W1-M09, W1-M10 |
| Week 1 (SG1) | Mother registration (wizard API): drafts, idempotency, unknown values, validation | 18 | PASS 18 | PASS | API (live server) + DB/audit read-back where stated | W1-G01, W1-G02, W1-G03, W1-G04, W1-G05, W1-G06, W1-G07, W1-G08, W1-G09, W1-G10, W1-G11, W1-G12, W1-G13, W1-G14, W1-G15, W1-G16, W1-G17, W1-G18 |
| Week 1 (SG1) | Identity: shared phones, search, one active pregnancy, phone confirmation | 9 | PASS 9 | PASS | API (live server) + DB/audit read-back where stated | W1-D01, W1-D02, W1-D03, W1-D04, W1-D05, W1-D06, W1-D07, W1-D08, W1-D09 |
| Week 1 (SG1) | Facility / organisation isolation | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W1-I01, W1-I02, W1-I03, W1-I04 |
| Week 1 (SG1) | Audit trail (append-only, no patient content) | 6 | PASS 6 | PASS | API (live server) + DB/audit read-back where stated | W1-U01, W1-U02, W1-U03, W1-U04, W1-U05, W1-U06 |
| Week 1 (SG1) | Overview dashboards and workload | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W1-O01, W1-O02, W1-O03, W1-O04 |
| Week 2 (SG2) | dating | 5 | PASS 5 | PASS | API (live server) + DB/audit read-back where stated | W2-T01, W2-T02, W2-T03, W2-T04, W2-T05 |
| Week 2 (SG2) | care plan | 5 | PASS 5 | PASS | API (live server) + DB/audit read-back where stated | W2-P01, W2-P02, W2-P03, W2-P04, W2-P05 |
| Week 2 (SG2) | appointments | 9 | PASS 9 | PASS | API (live server) + DB/audit read-back where stated | W2-V01, W2-V02, W2-V03, W2-V04, W2-V05, W2-V06, W2-V07, W2-V08, W2-V09 |
| Week 2 (SG2) | tasks | 9 | PASS 9 | PASS | API (live server) + DB/audit read-back where stated | W2-K01, W2-K02, W2-K03, W2-K04, W2-K05, W2-K06, W2-K07, W2-K08, W2-K09 |
| Week 2 (SG2) | files | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W2-F01, W2-F02, W2-F03, W2-F04 |
| Week 2 (SG2) | reports | 5 | PASS 5 | PASS | API (live server) + DB/audit read-back where stated | W2-I01, W2-I02, W2-I03, W2-I04, W2-I05 |
| Week 2 (SG2) | observations | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W2-B01, W2-B02, W2-B03, W2-B04 |
| Week 2 (SG2) | prescriptions | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W2-X01, W2-X02, W2-X03, W2-X04 |
| Week 2 (SG2) | local contacts | 3 | PASS 3 | PASS | API (live server) + DB/audit read-back where stated | W2-L01, W2-L02, W2-L03 |
| Week 2 (SG2) | referrals | 7 | PASS 7 | PASS | API (live server) + DB/audit read-back where stated | W2-E01, W2-E02, W2-E03, W2-E04, W2-E05, W2-E06, W2-E07 |
| Week 2 (SG2) | next action | 2 | PASS 2 | PASS | API (live server) + DB/audit read-back where stated | W2-N01, W2-N02 |
| Week 2 (SG2) | birth plan | 5 | PASS 5 | PASS | API (live server) + DB/audit read-back where stated | W2-H01, W2-H02, W2-H03, W2-H04, W2-H05 |
| Week 2 (SG2) | urgent help | 2 | PASS 2 | PASS | API (live server) + DB/audit read-back where stated | W2-H06, W2-H07 |
| Week 2 (SG2) | caregiver | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W2-C01, W2-C02, W2-C03, W2-C04 |
| Week 2 (SG2) | assessment | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W2-Z01, W2-Z02, W2-Z03, W2-Z04 |
| Week 2 (SG2) | care team | 2 | PASS 2 | PASS | API (live server) + DB/audit read-back where stated | W2-Z05, W2-Z06 |
| Week 2 (SG2) | handover | 2 | PASS 2 | PASS | API (live server) + DB/audit read-back where stated | W2-W01, W2-W02 |
| Week 3 (SG3) | messaging | 16 | PASS 16 | PASS | API (live server) + DB/audit read-back where stated | W3-P01, W3-P02, W3-P03, W3-P04, W3-P05, W3-P06, W3-Q01, W3-Q02, W3-Q03, W3-Q04, W3-O01, W3-O02, W3-O03, W3-M04, W3-O04, W3-O05 |
| Week 3 (SG3) | webhook | 3 | PASS 3 | PASS | API (live server) + DB/audit read-back where stated | W3-H01, W3-H02, W3-H03 |
| Week 3 (SG3) | delivery | 15 | PASS 15 | PASS | API (live server) + DB/audit read-back where stated | W3-D01, W3-D02, W3-D03, W3-D04, W3-D05, W3-D06, W3-D07, W3-F01, W3-F02, W3-F03, W3-F04, W3-F05, W3-F06, W3-F07, W3-F08 |
| Week 3 (SG3) | inbox | 15 | PASS 15 | PASS | API (live server) + DB/audit read-back where stated | W3-N01, W3-N02, W3-N03, W3-N04, W3-N05, W3-N06, W3-N07, W3-N08, W3-N09, W3-N10, W3-N11, W3-N12, W3-M01, W3-M02, W3-M03 |
| Week 4 (SG4) | birth | 10 | PASS 10 | PASS | API (live server) + DB/audit read-back where stated | W4-B01, W4-B02, W4-B03, W4-B04, W4-B05, W4-B06, W4-B07, W4-B08, W4-B09, W4-B10 |
| Week 4 (SG4) | children | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W4-C01, W4-C02, W4-C03, W4-C04 |
| Week 4 (SG4) | discharge | 5 | PASS 5 | PASS | API (live server) + DB/audit read-back where stated | W4-D01, W4-D02, W4-D03, W4-D04, W4-D05 |
| Week 4 (SG4) | loss | 15 | PASS 15 | PASS | API (live server) + DB/audit read-back where stated | W4-L01, W4-L02, W4-L03, W4-L04, W4-L05, W4-L06, W4-L07, W4-L08, W4-L09, W4-L10, W4-L11, W4-L12, W4-L13, W4-L14, W4-L15 |
| Week 4 (SG4) | follow-up | 8 | PASS 8 | PASS | API (live server) + DB/audit read-back where stated | W4-F01, W4-F02, W4-F03, W4-F04, W4-F05, W4-F06, W4-F07, W4-F08 |
| Week 4 (SG4) | transfer | 15 | PASS 15 | PASS | API (live server) + DB/audit read-back where stated | W4-T01, W4-T02, W4-T03, W4-T04, W4-T05, W4-T06, W4-T07, W4-T08, W4-T09, W4-T10, W4-T11, W4-T12, W4-T13, W4-T14, W4-T15 |
| Week 4 (SG4) | readmission | 2 | PASS 2 | PASS | API (live server) + DB/audit read-back where stated | W4-R01, W4-R02 |
| Week 4 (SG4) | concerns | 6 | PASS 6 | PASS | API (live server) + DB/audit read-back where stated | W4-P01, W4-P02, W4-P03, W4-P04, W4-P05, W4-P06 |
| Week 4 (SG4) | family planning | 2 | PASS 2 | PASS | API (live server) + DB/audit read-back where stated | W4-N01, W4-N02 |
| Week 4 (SG4) | postpartum view | 1 | PASS 1 | PASS | API (live server) + DB/audit read-back where stated | W4-V01 |
| Week 5 (SG5) | child plan | 4 | PASS 4 | PASS | API (live server) + DB/audit read-back where stated | W5-P01, W5-P02, W5-P03, W5-P04 |
| Week 5 (SG5) | vaccines | 8 | PASS 8 | PASS | API (live server) + DB/audit read-back where stated | W5-V01, W5-V02, W5-V03, W5-V04, W5-V05, W5-V06, W5-V07, W5-V08 |
| Week 5 (SG5) | measurements | 5 | PASS 5 | PASS | API (live server) + DB/audit read-back where stated | W5-M01, W5-M02, W5-M03, W5-M04, W5-M05 |
| Week 5 (SG5) | milestones | 1 | PASS 1 | PASS | API (live server) + DB/audit read-back where stated | W5-M06 |
| Week 5 (SG5) | child referrals | 2 | PASS 2 | PASS | API (live server) + DB/audit read-back where stated | W5-R01, W5-R02 |
| Week 5 (SG5) | child care | 1 | PASS 1 | PASS | API (live server) + DB/audit read-back where stated | W5-R03 |
| Week 5 (SG5) | guardians | 6 | PASS 6 | PASS | API (live server) + DB/audit read-back where stated | W5-G01, W5-G02, W5-G03, W5-G04, W5-G05, W5-G06 |
| Week 5 (SG5) | content | 11 | PASS 11 | PASS | API (live server) + DB/audit read-back where stated | W5-C01, W5-C02, W5-C03, W5-C04, W5-C05, W5-C06, W5-C07, W5-C08, W5-C09, W5-C10, W5-C11 |
| Week 5 (SG5) | offline sync | 11 | PASS 11 | PASS | API (live server) + DB/audit read-back where stated | W5-S01, W5-S02, W5-S03, W5-S04, W5-S05, W5-S06, W5-S07, W5-S08, W5-S09, W5-S10, W5-S11 |
| Week 5 (SG5) | continuity | 5 | PASS 5 | PASS | API (live server) + DB/audit read-back where stated | W5-E01, W5-E02, W5-E03, W5-E04, W5-E05 |
| Edge, concurrency, cross-module | routes | 9 | PASS 9 | PASS | API (live server) + DB/audit read-back where stated | X-R01, X-R02, X-R03, X-R04, X-R05, X-R06, X-R07, X-R09, X-R10 |
| Edge, concurrency, cross-module | edge | 9 | PASS 9 | PASS | API (live server) + DB/audit read-back where stated | X-R08, X-B01, X-B02, X-B03, X-B04, X-B05, X-B06, X-B07, X-B08 |
| Edge, concurrency, cross-module | auth | 2 | PASS 2 | PASS | API (live server) + DB/audit read-back where stated | X-S01, X-S02 |
| Edge, concurrency, cross-module | concurrency | 5 | PASS 5 | PASS | API (live server) + DB/audit read-back where stated | X-C01, X-C02, X-C02b, X-C03, X-C04 |
| Edge, concurrency, cross-module | cross-module | 7 | PASS 7 | PASS | API (live server) + DB/audit read-back where stated | X-M01, X-M02, X-M03, X-M04, X-M05, X-M06, X-M07 |
| Edge, concurrency, cross-module | privacy | 2 | FAIL 1, PASS 1 | PARTIAL | API (live server) + DB/audit read-back where stated | X-P01, X-P02 |
| Edge, concurrency, cross-module | reliability | 1 | PASS 1 | PASS | API (live server) + DB/audit read-back where stated | X-P03 |
| Browser A | login | 3 | PASS 3 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-A01, UI-A02, UI-A04 |
| Browser A | routing | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-A03 |
| Browser A | navigation | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-A05 |
| Browser A | mothers | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-B01 |
| Browser A | pregnancy record | 2 | PASS 2 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-B02, UI-B03 |
| Browser A | care | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-B04 |
| Browser A | records | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-B05 |
| Browser A | registration | 3 | PASS 3 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-C00, UI-C01, UI-C02 |
| Browser A | birth | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-D01 |
| Browser A | child | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-D02 |
| Browser A | child care | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-D03 |
| Browser A | roles | 4 | PASS 4 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-D04, UI-E01, UI-E02, UI-E03 |
| Browser A | content | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-E04 |
| Browser A | transfers | 2 | PASS 2 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-F01, UI-F02 |
| Browser A | isolation | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-F03 |
| Browser A | admin | 2 | PASS 2 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-G01, UI-G02 |
| Browser A | pages | 5 | PASS 5 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-G03, UI-G04, UI-G05, UI-G06, UI-G07 |
| Browser A | responsive | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-H01 |
| Browser A | public | 1 | PASS 1 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-H02 |
| Browser P | offline | 5 | PASS 5 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-O01, UI-O02, UI-O03, UI-O04, UI-O05 |
| Browser B | offline | 4 | FAIL 4 | FAIL | Real browser (headless Edge 158, CDP) against the production build | UI-O06, UI-O07, UI-O08, UI-O09 |
| Browser N | offline | 4 | PASS 4 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-N01, UI-N02, UI-N03, UI-N04 |
| Browser C | offline sync | 2 | PASS 2 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-S01, UI-S02 |
| Browser C | offline | 2 | PASS 2 | PASS | Real browser (headless Edge 158, CDP) against the production build | UI-S03, UI-S04 |

**API route coverage:** 159 of 159 OpenAPI routes were called at least once by the campaign (`evidence/route_coverage.json`).

## Every check

### Setup — PASS 4

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| S0-1 | PASS | seed | seeded users sign in |  |
| S0-2 | PASS | admin | org admin creates facility A2 via API | HTTP 201 |
| S0-3 | PASS | admin | org admin creates 7 synthetic staff accounts via API |  |
| S0-4 | PASS | migrator | org B (facility, coordinator, nurse, admin), disabled account, messaging channel + test templates | migrator-only setup (no API exists); recorded as setup, not verification |

### Week 1 (SG1) — PASS 68

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| W1-A01 | PASS | login | unauthenticated /auth/me is refused |  |
| W1-A02 | PASS | login | wrong password is refused (401) with a generic message | HTTP 401 Invalid username or password |
| W1-A02b | PASS | login | an unknown username gets the identical response (no account enumeration) |  |
| W1-A03 | PASS | login | login without the CSRF header is refused (403) | HTTP 403 Missing or invalid CSRF header |
| W1-A04 | PASS | login | a disabled account cannot sign in | HTTP 401 |
| W1-A05 | PASS | login | repeated failures stay a generic 401 (no lockout oracle) | codes=[401, 401, 401, 401, 401, 401] |
| W1-A05b | PASS | login | after the limit, attempts are recorded as throttled (server-side) | throttled flags=[False, False, False, False, False, True] |
| W1-A06 | PASS | session | valid login sets a session; /auth/me returns memberships with capabilities |  |
| W1-A07 | PASS | session | session cookies are present (httpOnly is set server-side; JS never reads tokens) |  |
| W1-A08 | PASS | session | refresh rotates the session | HTTP 200 |
| W1-A09 | PASS | session | logout ends the session (next /auth/me is 401) | logout 204, me 401 |
| W1-A10 | PASS | roles | an account with no facility membership signs in but sees no facilities | memberships=[] |
| W1-A11 | PASS | roles | no-membership account gets an empty worklist |  |
| W1-R01 | PASS | capabilities | doctor holds clinical capabilities; ASHA does not |  |
| W1-R02 | PASS | capabilities | ANM has the same capabilities as nurse (M008 default) |  |
| W1-R03 | PASS | capabilities | ASHA lacks facility-level birth/transfer/guardian verification |  |
| W1-R04 | PASS | admin | org admin is a separate grant (admin1 has no facility membership) |  |
| W1-M01 | PASS | staff list | org admin lists organisation staff | HTTP 200 |
| W1-M02 | PASS | isolation | org admin cannot list another organisation's staff (404) |  |
| W1-M03 | PASS | isolation | a coordinator (not an org admin) cannot open the admin staff list |  |
| W1-M04 | PASS | membership | org admin grants a membership at another facility | HTTP 201 |
| W1-M05 | PASS | membership | org admin cannot grant themself a clinical membership (self-grant refused) | HTTP 403 You cannot give yourself access or change your own role. Ask another administrato… |
| W1-M06 | PASS | membership | a disabled account cannot be granted a membership | HTTP 409 This account is disabled. |
| W1-M07 | PASS | membership | org admin changes a role | HTTP 200 |
| W1-M08 | PASS | membership | org admin revokes a membership (row kept, not deleted) | HTTP 204 |
| W1-M09 | PASS | membership | DB: revoked membership kept with revoked_at set |  |
| W1-M10 | PASS | isolation | org admin cannot grant at another organisation's facility | HTTP 404 Not found |
| W1-G01 | PASS | drafts | save a server-side registration draft | HTTP 201 |
| W1-G02 | PASS | drafts | update the draft (version-checked) | HTTP 200 |
| W1-G03 | PASS | drafts | stale draft update is refused (409) |  |
| W1-G04 | PASS | drafts | another staff member cannot open the draft (404) |  |
| W1-G05 | PASS | drafts | author lists own drafts |  |
| W1-G06 | PASS | register | register a mother with a draft (201) | HTTP 201 |
| W1-G07 | PASS | idempotency | replay with the same Idempotency-Key returns the same record | HTTP 201 |
| W1-G08 | PASS | drafts | completed draft is gone (404) after registration |  |
| W1-G09 | PASS | dating | provisional EDD from LMP is labelled awaiting a clinician |  |
| W1-G10 | PASS | dating | EDD = LMP + 280 (implementation rule D16) | 2027-04-11 |
| W1-G11 | PASS | persistence | DB: person, active episode at facility A, phone normalised |  |
| W1-G12 | PASS | unknown | registration with unknown age, no phone and no LMP is accepted | HTTP 201 |
| W1-G13 | PASS | unknown | unknown facts stay unknown (no EDD, no invented age; pending DATING_UNKNOWN, NO_PHONE) |  |
| W1-G14 | PASS | validation | missing identity is refused with a useful 422 | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': "Value error, give the mother's … |
| W1-G15 | PASS | validation | invalid phone refused; 422 never echoes submitted values | HTTP 422 [{'type': 'value_error', 'loc': ['body', 'identity', 'phone'], 'msg': 'Value erro… |
| W1-G16 | PASS | roles | ASHA may register (REGISTER_MOTHER is an everyday capability) | HTTP 201 |
| W1-G17 | PASS | roles | ASHA sending a risk status is refused (403), not silently dropped | HTTP 403 Only a doctor can record the risk status. |
| W1-G18 | PASS | isolation | another organisation cannot register at facility A (404) | HTTP 404 Not found |
| W1-D01 | PASS | shared phone | a second person with the same phone is registered separately | HTTP 201 |
| W1-D02 | PASS | shared phone | search by phone returns both as separate rows (never merged) | 2 rows |
| W1-D03 | PASS | search | partial name search finds the mother |  |
| W1-D04 | PASS | isolation | another organisation's search returns nothing for her phone |  |
| W1-D05 | PASS | isolation | facility A2 (same org) search does not return facility A's mother |  |
| W1-D06 | PASS | one active pregnancy | a second active pregnancy for the same mother is refused (409) and points to the active one | HTTP 409 {'message': 'She already has an active pregnancy record.', 'episode_id': 'ba78a08… |
| W1-D07 | PASS | legacy intake | legacy person intake works and does not merge by phone | HTTP 201 |
| W1-D08 | PASS | one active pregnancy | legacy episode create; a second is refused (409) | 201/409 |
| W1-D09 | PASS | phone confirmation | staff confirm the phone with the family | HTTP 200 |
| W1-I01 | PASS | records | facility A2 coordinator cannot open facility A's pregnancy (404) |  |
| W1-I02 | PASS | records | organisation B cannot open the person or episode (404) |  |
| W1-I03 | PASS | records | no-membership account cannot open the episode (404) |  |
| W1-I04 | PASS | records | a malformed id is 404, not a 500 |  |
| W1-U01 | PASS | view | org admin reads the organisation audit view (paged) | HTTP 200, 38 events |
| W1-U02 | PASS | view | registration and admin actions appear in the org audit | 38 events, e.g. ['change_role', 'create', 'grant', 'list_staff', 'read', 'registration.cre… |
| W1-U03 | PASS | privacy | audit rows carry no synthetic names |  |
| W1-U04 | PASS | isolation | organisation B's audit view shows none of organisation A's events |  |
| W1-U05 | PASS | isolation | org B admin cannot open org A's audit (404) |  |
| W1-U06 | PASS | append-only | audit table is append-only for the app role (DB grants test) and holds rows | 74 rows |
| W1-O01 | PASS | dashboards | overview summary and trends load for a coordinator | 200/200 |
| W1-O02 | PASS | isolation | org B trends show no organisation-A registrations |  |
| W1-O03 | PASS | workload | facility workload lists staff | HTTP 200 |
| W1-O04 | PASS | isolation | workload of another organisation's facility is 404 |  |

### Week 2 (SG2) — PASS 76

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| W2-T01 | PASS | read | dating history readable | HTTP 200 |
| W2-T02 | PASS | provisional | registration created a PROVISIONAL dating entry | PROVISIONAL |
| W2-T03 | PASS | roles | ASHA cannot confirm dating (clinician only) | HTTP 403 Only a clinician can do this. |
| W2-T04 | PASS | confirm | doctor confirms dating | HTTP 200 |
| W2-T05 | PASS | correct | doctor corrects dating; earlier entry kept as history | HTTP 201 |
| W2-P01 | PASS | templates | only the synthetic placeholder template is available (D05 approved template not loaded) | ['SYNTHETIC PLACEHOLDER – NOT CLINICALLY APPROVED'] |
| W2-P02 | PASS | roles | coordinator cannot publish a care plan (clinician only) | HTTP 403 Only a clinician can do this. |
| W2-P03 | PASS | publish | doctor publishes the plan | HTTP 201 |
| W2-P04 | PASS | generation | publishing created appointments (visits) and tasks (non-visit items) | 2 appts, 2 tasks |
| W2-P05 | PASS | isolation | another organisation cannot read the plan (404) |  |
| W2-V01 | PASS | confirm | confirm an appointment with an actual date/time | HTTP 200 |
| W2-V02 | PASS | concurrency | a stale version is refused (409) |  |
| W2-V03 | PASS | family report | family report stored separately (DB) while the staff status stays CONFIRMED; shown via next-action | HTTP 200 status=CONFIRMED family_report(DB)=DONE |
| W2-V04 | PASS | missed | mark missed | HTTP 200 |
| W2-V05 | PASS | missed | a missed visit creates exactly one follow-up task | 1 tasks |
| W2-V06 | PASS | transitions | MISSED -> MISSED is refused (409); no second task | HTTP 409 Cannot change from MISSED to MISSED. |
| W2-V07 | PASS | reschedule | reschedule creates a successor appointment | HTTP 201 |
| W2-V08 | PASS | reschedule | a second reschedule of the same appointment is refused (one successor) | HTTP 409 This record was changed by someone else. Reload it and try again. |
| W2-V09 | PASS | isolation | another organisation cannot change the appointment (404) |  |
| W2-K01 | PASS | assign | owner must work at the task's facility (422) | HTTP 422 Owner and backup must work at this facility. |
| W2-K02 | PASS | assign | backup must differ from owner (422) | HTTP 422 The backup must be a different person. |
| W2-K03 | PASS | assign | assign owner + backup | HTTP 200 |
| W2-K04 | PASS | worklist | the task appears in the owner's 'mine' worklist |  |
| W2-K05 | PASS | attempt | record an attempt with a barrier (awaiting patient) | HTTP 200 |
| W2-K06 | PASS | close | close with a distinct outcome (UNREACHABLE) | HTTP 200 |
| W2-K07 | PASS | transitions | closing a closed task is refused (409) | HTTP 409 Cannot change from COMPLETED to COMPLETED. |
| W2-K08 | PASS | isolation | facility A2 cannot act on facility A's task (404) |  |
| W2-K09 | PASS | persistence | DB: closure recorded with outcome, reason and closed_at |  |
| W2-F01 | PASS | upload | upload a synthetic PDF for the mother | HTTP 201 |
| W2-F02 | PASS | validation | a non-PDF/JPEG/PNG upload is refused (415) | HTTP 415 Only PDF, JPEG and PNG files are accepted. |
| W2-F03 | PASS | download | download returns the same bytes |  |
| W2-F04 | PASS | isolation | another organisation cannot download it (404) |  |
| W2-I01 | PASS | request | request an investigation | HTTP 201 |
| W2-I02 | PASS | received | record the report received with its file | HTTP 200 |
| W2-I03 | PASS | roles | nurse cannot mark a report reviewed (clinician only) | HTTP 403 Only a clinician can do this. |
| W2-I04 | PASS | review | doctor marks the report reviewed | HTTP 200 |
| W2-I05 | PASS | validation | an unknown step is refused (404/422) | HTTP 404 Not found |
| W2-B01 | PASS | record | record a raw measurement (stored as text, not interpreted) | HTTP 201 |
| W2-B02 | PASS | roles | ASHA cannot enter a clinician finding (403) | HTTP 403 Only a clinician can do this. |
| W2-B03 | PASS | correct | correction supersedes; the original value is kept | HTTP 201 |
| W2-B04 | PASS | persistence | DB: both values exist; the old one is superseded |  |
| W2-X01 | PASS | record | record a prescription from a document (unreviewed) | HTTP 201 |
| W2-X02 | PASS | roles | nurse cannot transcribe/confirm (clinician only) | HTTP 403 Only a clinician can do this. |
| W2-X03 | PASS | validation | UNCLEAR with instruction text is refused (422) | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': 'Value error, an unclear instruc… |
| W2-X04 | PASS | review | doctor flags UNCLEAR; review work is opened | HTTP 200 |
| W2-L01 | PASS | create | create a local service contact | HTTP 201 |
| W2-L02 | PASS | verify | verify the contact | HTTP 200 |
| W2-L03 | PASS | isolation | another organisation's list does not include it |  |
| W2-E01 | PASS | roles | nurse cannot create a referral (clinician chooses destination/urgency) | HTTP 403 Only a clinician can do this. |
| W2-E02 | PASS | create | doctor creates a referral with an owner | HTTP 201 |
| W2-E03 | PASS | transitions | skipping to FOLLOW_UP_COMPLETED is refused (409) | HTTP 409 Cannot change from SENT to FOLLOW_UP_COMPLETED. |
| W2-E04 | PASS | lifecycle | SENT -> CONTACTED -> ATTENDED -> ADVICE_RECEIVED | 200,200,200 |
| W2-E05 | PASS | follow-up | returned advice opens follow-up work | 4 open tasks |
| W2-E06 | PASS | validation | closing without a reason is refused (422) | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': 'Value error, closing needs a re… |
| W2-E07 | PASS | lifecycle | follow-up completed | HTTP 200 |
| W2-N01 | PASS | read | next-action loads (one next step, no clinical advice) | HTTP 200 |
| W2-N02 | PASS | isolation | another organisation cannot read it (404) |  |
| W2-H01 | PASS | read | birth plan loads | HTTP 200 |
| W2-H02 | PASS | roles | coordinator cannot choose the referral site (clinician only) | HTTP 403 Only a clinician can choose the referral site. |
| W2-H03 | PASS | edit | coordinator records place, companion and transport | HTTP 200 |
| W2-H04 | PASS | verify | staff verify the plan with the family | HTTP 200 |
| W2-H05 | PASS | family report | family 'need help' report recorded | HTTP 200 |
| W2-H06 | PASS | public | public urgent-help page by facility (no sign-in) | HTTP 200 |
| W2-H07 | PASS | privacy | public urgent help never returns patient data |  |
| W2-C01 | PASS | consent | a grant without the mother's consent is refused | HTTP 422 Record that the mother gave this consent herself, in front of you. |
| W2-C02 | PASS | grant | staff record a caregiver grant with consent and verification | HTTP 201 |
| W2-C03 | PASS | revoke | revoke with a reason; grant kept as history | HTTP 200 |
| W2-C04 | PASS | isolation | another organisation cannot list the grants (404) |  |
| W2-Z01 | PASS | record | nurse records the initial assessment | HTTP 200 |
| W2-Z02 | PASS | roles | ASHA cannot record the clinical assessment (403) | HTTP 403 Only a doctor, nurse or ANM can record the clinical assessment. |
| W2-Z03 | PASS | risk | only a doctor records a risk status (recorded, never computed) | 403/200 |
| W2-Z04 | PASS | labs | lab result completed and verified | HTTP 200 |
| W2-Z05 | PASS | disabled | a disabled account cannot join the care team (422) | HTTP 422 Choose a asha who works at this facility. |
| W2-Z06 | PASS | assign | assign ASHA and doctor (active, at the facility, fitting role) | HTTP 200 |
| W2-W01 | PASS | move work | coordinator hands an unavailable worker's open work to another | HTTP 200 {'owner_moved': 1, 'backup_moved': 0} |
| W2-W02 | PASS | validation | handover to someone who does not work here is refused | HTTP 422 The new owner must work at this facility. |

### Week 3 (SG3) — PASS 49

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| W3-P01 | PASS | preferences | contact preferences readable (no consent yet) | HTTP 200 |
| W3-P02 | PASS | consent | no consent: a reminder is refused (409) | HTTP 409 Record her consent to WhatsApp messages first (Contact preferences). |
| W3-P03 | PASS | preferences | safe hours must be given as a pair (422) | HTTP 422 Give both safe hours, start before end. |
| W3-P04 | PASS | preferences | record consent, safe hours, minimal detail (who/when recorded) | HTTP 200 |
| W3-P05 | PASS | isolation | another organisation cannot read the preferences (404) |  |
| W3-P06 | PASS | templates | approved (synthetic) templates listed for the organisation | HTTP 200 |
| W3-Q01 | PASS | queue | reminder queued (QUEUED) with the minimal template | HTTP 201 |
| W3-Q02 | PASS | subject | DB: the reminder is tagged as about the PREGNANCY (episode) |  |
| W3-Q03 | PASS | worker | the simulated worker submits it once | {'SUBMITTED': 1} |
| W3-Q04 | PASS | worker | a second pass sends nothing more |  |
| W3-H01 | PASS | verify | subscription challenge answered with the right token | HTTP 200 |
| W3-H02 | PASS | verify | wrong verify token refused | HTTP 403 Forbidden |
| W3-H03 | PASS | signature | a badly signed webhook is refused and changes nothing | HTTP 401 Invalid signature |
| W3-D01 | PASS | callbacks | delivered callback applied | HTTP 200 |
| W3-D02 | PASS | duplicate | a duplicate callback is harmless |  |
| W3-D03 | PASS | ordering | an older 'sent' arriving late never moves it backwards |  |
| W3-D04 | PASS | ordering | read advances it |  |
| W3-D05 | PASS | early callback | a callback for a not-yet-recorded id is held, not lost |  |
| W3-D06 | PASS | early callback | when the submission is recorded, the held status is applied | DELIVERED |
| W3-D07 | PASS | failed | a later 'failed' wins over delivered and is chased |  |
| W3-F01 | PASS | retry | a transient provider error leaves it QUEUED for retry with backoff | QUEUED/RETRYING/1 |
| W3-F02 | PASS | retry | after the maximum attempts it is FAILED (no endless retry) | FAILED attempts=5 |
| W3-F03 | PASS | unknown | no answer from the provider gives UNKNOWN, never resent | UNKNOWN sends=1 |
| W3-F04 | PASS | failures queue | failed and unknown messages appear in the facility failures queue | 3 items |
| W3-F05 | PASS | call instead | each failed/unknown message got one 'call instead' task | 2 tasks |
| W3-F06 | PASS | call instead | 'call instead' action is idempotent (still one task) | HTTP 200 |
| W3-F07 | PASS | resolve | a failure can be resolved and leaves the queue | HTTP 200 |
| W3-F08 | PASS | isolation | another organisation cannot see the failures queue (404) |  |
| W3-O01 | PASS | opt-out | staff record an opt-out | HTTP 200 |
| W3-O02 | PASS | opt-out | a message queued before the opt-out is blocked at send time | BLOCKED/OPTED_OUT |
| W3-O03 | PASS | opt-out | new messages are refused after opt-out (call instead) | HTTP 409 She has opted out of messages. Call her instead. |
| W3-N01 | PASS | dedupe | a repeated inbound webhook creates one inbox item | 1 items |
| W3-N02 | PASS | shared phone | a message from a shared number arrives UNLINKED (not auto-matched) |  |
| W3-N03 | PASS | roles | unlinked messages are visible to the coordinator, not to an ASHA | coord 1 / asha 0 |
| W3-N04 | PASS | identity | linking requires a recorded identity check (422 without) | HTTP 422 [{'type': 'missing', 'loc': ['body', 'identity_check'], 'msg': 'Field required', … |
| W3-N05 | PASS | identity | coordinator links it after a call-back check | HTTP 200 |
| W3-N06 | PASS | ownership | assign an owner and backup | HTTP 200 |
| W3-N07 | PASS | reply | the owner replies inside the 24h window (queued as TEXT about the MOTHER) | HTTP 200 |
| W3-N08 | PASS | reply | DB: reply row is TEXT, subject MOTHER |  |
| W3-N09 | PASS | reply | the simulated worker sends the reply |  |
| W3-N10 | PASS | close | close with an outcome | HTTP 200 |
| W3-N11 | PASS | isolation | another organisation cannot open the item (404) |  |
| W3-N12 | PASS | summary | inbox summary loads | HTTP 200 |
| W3-M01 | PASS | media | the voice note is fetched (simulated) and stored | fetched=1 state=STORED |
| W3-M02 | PASS | media | an authorised coordinator plays it back | HTTP 200 |
| W3-M03 | PASS | media | another organisation cannot download it (404) |  |
| W3-M04 | PASS | history | the person's message history lists sent messages | HTTP 200 |
| W3-O04 | PASS | opt-out | an inbound STOP is accepted | HTTP 200 |
| W3-O05 | PASS | opt-out | inbound STOP from a SHARED phone opts out the person(s) on that number | opted_out=True (the number is shared by two synthetic mothers; behaviour per F020 is recor… |

### Week 4 (SG4) — PASS 68

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| W4-B01 | PASS | roles | ASHA cannot record a birth (403) |  |
| W4-B02 | PASS | isolation | facility A2 / org B cannot record it (404) |  |
| W4-B03 | PASS | record | nurse records a twin birth | HTTP 201 |
| W4-B04 | PASS | twins | two separate child records and persons, each linked to the mother and episode |  |
| W4-B05 | PASS | idempotency | retry with the same key returns the same twins (200) |  |
| W4-B06 | PASS | duplicate | a second birth without the key is refused (409) |  |
| W4-B07 | PASS | persistence | DB: exactly 2 child rows and 2 outcome rows (no duplicates) |  |
| W4-B08 | PASS | AT15 | update one twin (name; date set unknown) | HTTP 200 |
| W4-B09 | PASS | AT15 | the sibling is unchanged (version included) |  |
| W4-B10 | PASS | correction | birth correction keeps the earlier event as history | HTTP 200 |
| W4-C01 | PASS | AT29 | child registered without episode, mother or date (nothing invented) | HTTP 201 |
| W4-C02 | PASS | links | a mother/episode link must match the facility (valid link accepted) | HTTP 201 |
| W4-C03 | PASS | isolation | registering a child at another organisation's facility is refused (404) |  |
| W4-C04 | PASS | search | child list/search at the facility |  |
| W4-D01 | PASS | roles | nurse, coordinator and ASHA cannot discharge (doctor decision) |  |
| W4-D02 | PASS | AT16 | mother and twin A discharged on different dates |  |
| W4-D03 | PASS | AT16 | twin B is not discharged by either |  |
| W4-D04 | PASS | no metric | metric-like fields are not part of a discharge (ignored, never stored) |  |
| W4-D05 | PASS | correction | a correction supersedes and keeps the original |  |
| W4-L01 | PASS | subjects | queued messages carry their subject (PREGNANCY / MOTHER / CHILD / CHILD) | {'preg': 'PREGNANCY', 'mom': 'MOTHER', 'a': 'CHILD', 'b': 'CHILD'} |
| W4-L02 | PASS | report | an ASHA reports a neonatal loss for twin A; pause starts at once | HTTP 201 |
| W4-L03 | PASS | scope | only twin A's message is BLOCKED; pregnancy, mother and twin B stay QUEUED | {'preg': 'QUEUED', 'mom': 'QUEUED', 'a': 'BLOCKED', 'b': 'QUEUED'} |
| W4-L04 | PASS | send | the simulated worker sends the other three; twin A's is never sent | {'preg': 'SUBMITTED', 'mom': 'SUBMITTED', 'a': 'BLOCKED', 'b': 'SUBMITTED'} |
| W4-L05 | PASS | send-time check | a raced/retried message about twin A is blocked inside the send transaction |  |
| W4-L06 | PASS | enqueue | queueing anything new about twin A is refused (409) | HTTP 409 Messages about this are paused after a reported loss. |
| W4-L07 | PASS | duplicate | a repeated report returns the same open report (200), one pause |  |
| W4-L08 | PASS | failures | a paused message is not offered as a failure to chase |  |
| W4-L09 | PASS | confirm | nurse cannot confirm the outcome (doctor only) |  |
| W4-L10 | PASS | confirm | confirming needs the confirmed outcome and its source (422) — there is no free-text note field | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': 'Value error, confirming needs t… |
| W4-L11 | PASS | confirm | doctor confirms; the pause stays active | HTTP 200 |
| W4-L12 | PASS | lift | nurse cannot resume messages (403) |  |
| W4-L13 | PASS | lift | doctor lifts the pause; earlier paused messages stay BLOCKED (nothing re-sent) |  |
| W4-L14 | PASS | audit | loss/confirm/lift audited, scoped to org A, with no names |  |
| W4-L15 | PASS | pregnancy | a pregnancy-level loss pauses pregnancy messages; the mother's own reminder continues |  |
| W4-F01 | PASS | missed | a missed maternal contact creates exactly one follow-up task (repeat is a no-op) |  |
| W4-F02 | PASS | independent | twin B's contact completes independently of the mother's missed one | HTTP 200 |
| W4-F03 | PASS | owners | a contact owner must work at the facility (A2 nurse refused, 422) |  |
| W4-F04 | PASS | owners | a disabled account cannot own a contact (422) |  |
| W4-F05 | PASS | idempotency | keyed contact create returns the same contact on retry |  |
| W4-F06 | PASS | cancel | cancel with a reason | HTTP 200 |
| W4-F07 | PASS | caseload | the ASHA's caseload lists her own open contacts only |  |
| W4-F08 | PASS | worklist | the missed-contact task appears on /tasks with the mother as subject |  |
| W4-T01 | PASS | destinations | destinations list only facilities of the same organisation | ['Synthetic Verify Facility A2 f7fe'] |
| W4-T02 | PASS | roles | an ASHA cannot start a transfer (403) |  |
| W4-T03 | PASS | cross-org | transfer to another organisation is refused (422) | HTTP 422 Choose another facility of your organisation. |
| W4-T04 | PASS | request | transfer requested; pending | HTTP 201 |
| W4-T05 | PASS | pending | while pending: sender keeps access; receiver cannot open the record |  |
| W4-T06 | PASS | incoming | the named receiver sees the request (name + counts only) |  |
| W4-T07 | PASS | roles | an A2 ASHA who is not the named owner cannot accept (403) |  |
| W4-T08 | PASS | duplicate | a second pending transfer for the same child is refused (409) |  |
| W4-T09 | PASS | accept | the named receiver accepts; open work moves | HTTP 200 |
| W4-T10 | PASS | dates | moved tasks keep their original due dates; now at A2 with the receiver as owner |  |
| W4-T11 | PASS | access | after acceptance: receiver opens the child; the sender cannot |  |
| W4-T12 | PASS | idempotency | accepting again is a no-op (200, same counts) |  |
| W4-T13 | PASS | sibling | twin A stays at facility A |  |
| W4-T14 | PASS | decline | a declined transfer moves nothing (sender keeps the record) |  |
| W4-T15 | PASS | cancel | the sender can cancel a pending transfer | HTTP 200 |
| W4-R01 | PASS | roles | nurse cannot record a readmission (403) |  |
| W4-R02 | PASS | history | doctor records it; earlier discharges remain unchanged |  |
| W4-P01 | PASS | routing | a concern cannot be routed to an ASHA (422) | (concern content withheld) |
| W4-P02 | PASS | record | ASHA routes a private concern to the coordinator | (concern content withheld) |
| W4-P03 | PASS | privacy | the ASHA (not the owner) sees only a hidden count, never the text | (concern content withheld) |
| W4-P04 | PASS | routing | the coordinator sees it in 'mine' | (concern content withheld) |
| W4-P05 | PASS | close | the owner closes it with an outcome | (concern content withheld) |
| W4-P06 | PASS | audit | concern audit rows hold neither the text nor the category | (concern content withheld) |
| W4-N01 | PASS | roles | ASHA and coordinator cannot record or read FP notes (403) |  |
| W4-N02 | PASS | record | nurse records an administrative FP note; doctor reads it |  |
| W4-V01 | PASS | read | the mother's 'Birth and after' view lists her own records and visible children | children shown=1 (twin B moved) |

### Week 5 (SG5) — PASS 54

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| W5-P01 | PASS | roles | nurse and coordinator cannot approve the child plan (403) |  |
| W5-P02 | PASS | no invention | no planned doses exist until a clinician approves a plan |  |
| W5-P03 | PASS | approve | doctor approves plan v1 (3 planned doses) | HTTP 201 |
| W5-P04 | PASS | validation | a plan listing the same dose twice is refused (422) |  |
| W5-V01 | PASS | outside | outside dose recorded with source/evidence; it fills the planned row (case-insensitive), not a duplicate | HTTP 201 |
| W5-V02 | PASS | duplicate | recording the same dose again is refused (409) | HTTP 409 This dose is already recorded. Mark it in error first if it is wrong. |
| W5-V03 | PASS | verify | ASHA cannot verify (403); verbal evidence refused (422); nurse verifies with the card | 403/422/200 |
| W5-V04 | PASS | unknown | an unknown dose stays unknown (no date, no evidence, nothing to verify) |  |
| W5-V05 | PASS | given here | ASHA cannot record 'given here' (403); a vaccinator can (verified on entry); keyed retry returns the same dose |  |
| W5-V06 | PASS | plan change | plan v2: recorded doses untouched; X-2 rescheduled in place; Z-1 added; Y-1 (unknown) kept as recorded | [('Synthetic Vaccine W', '1'), ('Synthetic Vaccine X', '1'), ('Synthetic Vaccine X', '2'),… |
| W5-V07 | PASS | persistence | DB: exactly one live row for X-2 after the plan change (no duplicate dose/reminder) |  |
| W5-V08 | PASS | correction | marking a recorded dose in error keeps it and restores the planned dose (a stale version is refused first) | stale=409 err=200 |
| W5-M01 | PASS | raw | raw weight recorded; response says interpretation NONE and has no score/percentile field | HTTP 201 |
| W5-M02 | PASS | validation | a weight in cm is refused (structural unit check only) |  |
| W5-M03 | PASS | validation | zero/negative values and future dates are refused |  |
| W5-M04 | PASS | validation | an implausible value (400 kg) is accepted: no clinical range check exists by design | HTTP 201 — recorded as observed; any range check would be a clinical rule (needs approval) |
| W5-M05 | PASS | correction | correction supersedes and keeps the original value |  |
| W5-M06 | PASS | reported | milestone recorded as reported; no normal/delayed label |  |
| W5-R01 | PASS | create | ASHA cannot refer (403); doctor refers; keyed retry returns the same referral |  |
| W5-R02 | PASS | lifecycle | invalid jump refused (409); closing needs a reason (422); closed with a reason | 409/200/422/200 |
| W5-R03 | PASS | isolation | another organisation cannot read or write the child's care (404) |  |
| W5-G01 | PASS | claim | a claimed guardian is UNVERIFIED; no phone is taken |  |
| W5-G02 | PASS | access | an unverified guardian may not see the child's record |  |
| W5-G03 | PASS | verify | an ASHA cannot verify (403) |  |
| W5-G04 | PASS | verify | coordinator verifies with evidence; access for granted scopes only |  |
| W5-G05 | PASS | revoke | revocation removes access immediately; the link is kept as history |  |
| W5-G06 | PASS | isolation | another organisation cannot list or check guardians (404) |  |
| W5-C01 | PASS | audio | audio in a different language from the text is refused (422) |  |
| W5-C02 | PASS | roles | an ASHA cannot prepare content (403) |  |
| W5-C03 | PASS | publish | an unapproved draft cannot be published (409) |  |
| W5-C04 | PASS | approve | approval needs the language review first (409) |  |
| W5-C05 | PASS | approve | a coordinator cannot approve (clinician only, 403) |  |
| W5-C06 | PASS | public | approved but unpublished is not public (404) |  |
| W5-C07 | PASS | public | published content is public with the documented cache limit (max-age 3600) | public, max-age=3600 |
| W5-C08 | PASS | withdraw | withdrawal blocks the queued message carrying it and the public link returns 410 no-store |  |
| W5-C09 | PASS | withdraw | a withdrawn version can never be published again (409) |  |
| W5-C10 | PASS | isolation | organisation B cannot list organisation A's content (404 via facility) |  |
| W5-C11 | PASS | public | a malformed or unknown public link is 404 |  |
| W5-S01 | PASS | idempotency | the same draft sent 3 times: applied once (1 ledger row, 1 measurement), replays flagged |  |
| W5-S02 | PASS | idempotency | same operation id with different content is refused (409) |  |
| W5-S03 | PASS | identity | another worker replaying someone else's operation id gets 404 |  |
| W5-S04 | PASS | conflict | a draft based on a version changed online becomes a CONFLICT; the newer plan stands (not overwritten) | {'operation_id': '46c7dcf9-d066-45e6-a218-0ff87ed4f81c', 'result': 'CONFLICT', 'reason': '… |
| W5-S05 | PASS | conflict | an ASHA cannot see the conflict queue (403) |  |
| W5-S06 | PASS | conflict | the coordinator sees the held draft with both versions |  |
| W5-S07 | PASS | resolution | an authorised resolution applies the draft to the current record |  |
| W5-S08 | PASS | assignment | a worker not assigned to the visit is REJECTED (NOT_ASSIGNED) |  |
| W5-S09 | PASS | revalidation | membership revoked while offline: the draft is REJECTED at sync and nothing changes |  |
| W5-S10 | PASS | validation | a mother's visit cannot carry child measurements (422) |  |
| W5-S11 | PASS | audit | sync attempts are audited without the drafted note |  |
| W5-E01 | PASS | close | nurse cannot close the pregnancy record (403) |  |
| W5-E02 | PASS | close | doctor closes it; the child is unaffected; open maternal tasks are not silently closed | HTTP 200 |
| W5-E03 | PASS | close | closing twice is refused (409) |  |
| W5-E04 | PASS | child | after closure the child's care, measurements, doses and contacts all keep working | [200, 201, 201, 201] |
| W5-E05 | PASS | close | a closed pregnancy record accepts no new birth (409) | HTTP 409 This pregnancy record is closed. |

### Edge, concurrency, cross-module — FAIL 1, PASS 34

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| X-R01 | PASS | health | GET /health (no sign-in) is 200 and reveals nothing |  |
| X-R02 | PASS | admin | org admin lists the organisation's facilities |  |
| X-R03 | PASS | persistence | a mother's episodes list after reload |  |
| X-R04 | PASS | persistence | investigations, observations, prescriptions, referrals all read back after reload | {'investigations': 1, 'observations': 1, 'prescriptions': 1, 'referrals': 1} |
| X-R05 | PASS | isolation | those lists are 404 for another organisation |  |
| X-R06 | PASS | birth | the birth record reads back with history after reload |  |
| X-R07 | PASS | dating | record provisional dating on a mother registered with unknown dates | HTTP 201 |
| X-R08 | PASS | dates | an LMP in the future is refused (422) | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': 'Value error, last menstrual per… |
| X-R09 | PASS | readmission | mother readmission with an unknown date is recorded (date stays unknown) | HTTP 201 |
| X-R10 | PASS | drafts | discard a draft; it is gone afterwards |  |
| X-B01 | PASS | boundaries | 7 babies (above the 6 limit) and 0 babies are refused (422) |  |
| X-B02 | PASS | dates | a birth dated in the future, or a time without an exact date, is refused (422) |  |
| X-B03 | PASS | validation | a stillbirth cannot be given a child record/name (422) |  |
| X-B04 | PASS | dates | a discharge dated in the future is refused (422) |  |
| X-B05 | PASS | wrong subject | an episode id used as a child id is 404 (no cross-subject confusion) |  |
| X-B06 | PASS | size | an oversized registration draft is refused (413) | HTTP 413 This draft is too large to save. |
| X-B07 | PASS | webhook | a malformed, unsigned webhook body is refused without a 500 | HTTP 401 Invalid signature |
| X-B08 | PASS | webhook | a correctly signed webhook for an unknown channel is accepted and ignored (no 500) | HTTP 200 |
| X-S01 | PASS | revocation | disabling an account ends access on the very next request (active session) | 200 -> 401 |
| X-S02 | PASS | revocation | revoking a membership removes record access on the next request (no cached permissions) | 200 -> 404 |
| X-C01 | PASS | registration | 3 simultaneous registrations with one Idempotency-Key create one record | [201, 201, 201] |
| X-C02 | PASS | loss | 3 simultaneous loss reports give one report and one pause (integrity) | [200, 200, 201] |
| X-C02b | PASS | loss | ...and every caller gets 201 or the existing report (200), never a 500 | [200, 200, 201] |
| X-C03 | PASS | offline sync | the same draft synced 3 times at once applies once (1 measurement) | [(200, 'APPLIED', True), (200, 'APPLIED', False), (200, 'APPLIED', True)] |
| X-C04 | PASS | transfer | two receivers accepting at once: one acceptance, the other sees ACCEPTED (no double move) | [200, 200] |
| X-M01 | PASS | registration->plan->reminder->worker->ca… | a registered mother's plan reminder is queued, sent (simulated) and marked delivered; history shows it |  |
| X-M02 | PASS | birth->plan->loss pause->transfer | after transfer the receiver sees the child's plan and doses; the loss pause still applies |  |
| X-M03 | PASS | transfer->access | the sending facility can no longer open the child's care |  |
| X-M04 | PASS | pause follows the subject | the receiving facility also cannot queue messages about the paused child (409) | HTTP 409 Messages about this are paused after a reported loss. |
| X-M05 | PASS | offline sync->child record | measurements synced from offline drafts appear in the child's care history |  |
| X-M06 | PASS | follow-up->worklist | missed postnatal contacts reach the owner's worklist as MISSED_CONTACT tasks |  |
| X-M07 | PASS | overview | overview summary still loads with Week 4-5 data (child tasks included) | HTTP 200 |
| X-P01 | PASS | server log | the API server log contains no synthetic names, notes or concern text | names=0 notes=0 |
| X-P02 | FAIL | server log | phone numbers in access-log query strings (people search by phone) | 3 occurrence(s) — pre-existing design (GET /people?phone=); known risk R-1 |
| X-P03 | PASS | server log | no unhandled exception (traceback) in the API log during the campaign | tracebacks=0 |

### Browser — Part A: UI walk-through (online) — PASS 33

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| UI-A01 | PASS | browser | login page renders with username and password | screenshots/A01-login.png |
| UI-A02 | PASS | browser | wrong password shows an error and stays on the login page | screenshots/A02-login-error.png |
| UI-A03 | PASS | browser | a protected page without a session redirects to sign-in |  |
| UI-A04 | PASS | browser | coordinator signs in through the UI | screenshots/A04-home.png |
| UI-A05 | PASS | browser | navigation shows Week 1-5 pages (Today, Mothers, Children, Transfers, Field visits, Content) | DEVELOPMENT environment: synthetic data only. Not for real patients. / Skip to content / M… |
| UI-B01 | PASS | browser | search by name finds the synthetic mother in the UI | screenshots/B01-search.png |
| UI-B02 | PASS | browser | pregnancy record opens with the mother's name and tabs | screenshots/B02-record.png |
| UI-B03 | PASS | browser | every record tab opens (registration, care, records, birth plan, birth and after, family, messages) | Registration, Visits & tasks, Reports & records, Birth plan, Birth and after, Family, Mess… |
| UI-B04 | PASS | browser | care tab shows the published placeholder plan, appointments and tasks from the API |  |
| UI-B05 | PASS | browser | records tab shows the referral, report, prescription and observation created through the API | screenshots/B05-records.png |
| UI-C00 | PASS | browser | the wizard refuses to continue without the required 'How she came to us' and says so |  |
| UI-C01 | PASS | browser | a mother is registered end to end through the wizard UI (unknown age, no phone) | screenshots/C02-wizard-done.png |
| UI-C02 | PASS | browser | the UI-registered mother is persisted (API read-back) | HTTP 200 |
| UI-D01 | PASS | browser | nurse-capable coordinator records twins in the 'Birth and after' tab (placeholder names); two child links appear | screenshots/D01-birth-twins.png |
| UI-D02 | PASS | browser | child page opens as its own record (care / follow-up / discharge tabs) | screenshots/D02-child.png |
| UI-D03 | PASS | browser | raw measurement recorded through the UI; the form states there is no interpretation | screenshots/D03-measurement.png |
| UI-D04 | PASS | browser | a coordinator sees that only a clinician can record a discharge (no discharge form offered) | screenshots/D04-coordinator-discharge.png |
| UI-E01 | PASS | browser | doctor signs in |  |
| UI-E02 | PASS | browser | doctor is offered 'Record discharge' on the child page | screenshots/E02-doctor-discharge.png |
| UI-E03 | PASS | browser | doctor is offered 'Approve a plan' on the child care tab | screenshots/E03-doctor-plan.png |
| UI-E04 | PASS | browser | content page lists versions with lifecycle status | screenshots/E04-content.png |
| UI-F01 | PASS | browser | facility A2 nurse signs in |  |
| UI-F02 | PASS | browser | transfers page renders the incoming list | screenshots/F02-transfers.png |
| UI-F03 | PASS | browser | direct URL to another facility's record shows a not-found state (no data) | screenshots/F03-direct-url-denied.png |
| UI-G01 | PASS | browser | org admin signs in |  |
| UI-G02 | PASS | browser | admin console lists staff and facilities | screenshots/G02-admin.png |
| UI-G03 | PASS | browser | /inbox renders without an error state | screenshots/UI-G03-inbox.png |
| UI-G04 | PASS | browser | /workload renders without an error state | screenshots/UI-G04-workload.png |
| UI-G05 | PASS | browser | /insights renders without an error state | screenshots/UI-G05-insights.png |
| UI-G06 | PASS | browser | /today renders without an error state | screenshots/UI-G06-today.png |
| UI-G07 | PASS | browser | /children renders without an error state | screenshots/UI-G07-children.png |
| UI-H01 | PASS | browser | at 375px width the main pages have no horizontal page scroll | [["/today",true],["/mothers",true],["/children/d95e0856-3b96-4e7c-bfb1-63a335985a9d",true]… |
| UI-H02 | PASS | browser | public urgent-help page renders without sign-in | screenshots/H02-urgent-help.png |

### Browser — Part P: offline preparation (online) — PASS 5

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| UI-O01 | PASS | browser | ASHA signs in |  |
| UI-O02 | PASS | browser | service worker installed and controlling the page |  |
| UI-O03 | PASS | browser | service-worker cache holds only the app shell (no /api/ responses, no patient data) | 10 entries e.g. /, /index.html, /assets/FieldVisits-B4h0lOry.js, /assets/noto-sans-latin-5… |
| UI-O04 | PASS | browser | the caseload of assigned visits is listed | screenshots/O04-field-visits-online.png |
| UI-O05 | PASS | browser | IndexedDB caseload copy is minimal (id, label, subject name, date, version) and keyed to one user | [{"owner":"bdf0f9e1-25ea-496c-a0a9-cdf3d73d134b","n":7,"keys":["contact_id","label","subje… |

### Browser — Part B: offline RELOAD with servers stopped — FAIL 4

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| UI-O06 | FAIL | browser | with the web and API servers stopped, a reload of /field-visits is served from the service worker | screenshots/O06-offline-reload.png |
| UI-O07 | FAIL | browser | the app shows the offline state honestly |  |
| UI-O08 | FAIL | browser | an offline visit draft is created and stored in IndexedDB as 'pending' for this worker | [] |
| UI-O09 | FAIL | browser | after another offline reload the draft is still there | screenshots/O09-offline-draft-after-reload.png |

### Browser — Part N: offline on an already-open page (servers stopped, no reload) — PASS 4

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| UI-N01 | PASS | browser | connectivity lost on an open page (no reload): the worker stays on Field visits | screenshots/N01-offline-open-page.png |
| UI-N02 | PASS | browser | the app shows the offline state honestly |  |
| UI-N03 | PASS | browser | an offline visit draft is created with no network and stored in IndexedDB (pending/failed) for this worker | [{"op":"ed51a45a-573d-4c25-9be2-2ea5cda31fea","owner":"bdf0f9e1-25ea-496c-a0a9-cdf3d73d134… |
| UI-N04 | PASS | browser | the draft is shown with an honest not-sent state |  |

### Browser — Part C: reconnect, sync, sign-out, next user (final run, after the D-06 fix) — PASS 4

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| UI-S01 | PASS | browser | on reconnect the draft is sent automatically and marked 'Sent' | [{"op":"ed51a45a-573d-4c25-9be2-2ea5cda31fea","owner":"bdf0f9e1-25ea-496c-a0a9-cdf3d73d134… |
| UI-S02 | PASS | browser | 'Send now' again does not resend a synced draft; the server shows ONE completed visit | attempts before/after Send now=2/2 server=COMPLETED (server ledger count checked separatel… |
| UI-S03 | PASS | browser | signing out with an unsent draft shows the warning, then deletes this user's local drafts | unsent=1 warned=true left=0 dialog="1 visit draft(s) on this phone were not sent. Signing … |
| UI-S04 | PASS | browser | the next user (ANM) on the same browser sees no drafts from the previous user | screenshots/S04-next-user.png |
