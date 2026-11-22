# Authorization and privacy verification

_Generated from the campaign's evidence files (`evidence/results_*.json`); synthetic data only; local disposable database `matrisathi_verify`. Not a gate acceptance._

## Approach

- Two synthetic organisations (A with facilities A1 and A2; B with one facility) and staff in every role, including a **disabled** account and an account with **no membership**.
- Each protected route was called by the right role (expect success), the wrong role (expect 403/404), staff of the other facility and of the other organisation (expect 404: no existence leak), and anonymously (expect 401).
- Revocation was checked on the **next request** of an already signed-in session (X-S01, X-S02).
- Privacy: the API server log was scanned for synthetic names, notes and concern text; screenshots and reports omit concern content; the browser's Cache Storage and IndexedDB were inspected for what is kept on the device.
- No real patient data or files were used or opened. The previously identified possibly-real photo under `apps/api/.data` was not accessed; the verification API wrote files only to a scratch directory, and a count-only check confirmed nothing new under `.data`.

## Results — API: FAIL 1, PASS 130; browser: PASS 11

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
| W1-M02 | PASS | isolation | org admin cannot list another organisation's staff (404) |  |
| W1-M03 | PASS | isolation | a coordinator (not an org admin) cannot open the admin staff list |  |
| W1-M04 | PASS | membership | org admin grants a membership at another facility | HTTP 201 |
| W1-M05 | PASS | membership | org admin cannot grant themself a clinical membership (self-grant refused) | HTTP 403 You cannot give yourself access or change your own role. Ask another administrato… |
| W1-M06 | PASS | membership | a disabled account cannot be granted a membership | HTTP 409 This account is disabled. |
| W1-M07 | PASS | membership | org admin changes a role | HTTP 200 |
| W1-M08 | PASS | membership | org admin revokes a membership (row kept, not deleted) | HTTP 204 |
| W1-M09 | PASS | membership | DB: revoked membership kept with revoked_at set |  |
| W1-M10 | PASS | isolation | org admin cannot grant at another organisation's facility | HTTP 404 Not found |
| W1-G04 | PASS | drafts | another staff member cannot open the draft (404) |  |
| W1-G08 | PASS | drafts | completed draft is gone (404) after registration |  |
| W1-G16 | PASS | roles | ASHA may register (REGISTER_MOTHER is an everyday capability) | HTTP 201 |
| W1-G17 | PASS | roles | ASHA sending a risk status is refused (403), not silently dropped | HTTP 403 Only a doctor can record the risk status. |
| W1-G18 | PASS | isolation | another organisation cannot register at facility A (404) | HTTP 404 Not found |
| W1-D04 | PASS | isolation | another organisation's search returns nothing for her phone |  |
| W1-D05 | PASS | isolation | facility A2 (same org) search does not return facility A's mother |  |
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
| W1-O02 | PASS | isolation | org B trends show no organisation-A registrations |  |
| W1-O04 | PASS | isolation | workload of another organisation's facility is 404 |  |
| W2-T03 | PASS | roles | ASHA cannot confirm dating (clinician only) | HTTP 403 Only a clinician can do this. |
| W2-P01 | PASS | templates | only the synthetic placeholder template is available (D05 approved template not loaded) | ['SYNTHETIC PLACEHOLDER – NOT CLINICALLY APPROVED'] |
| W2-P02 | PASS | roles | coordinator cannot publish a care plan (clinician only) | HTTP 403 Only a clinician can do this. |
| W2-P05 | PASS | isolation | another organisation cannot read the plan (404) |  |
| W2-V09 | PASS | isolation | another organisation cannot change the appointment (404) |  |
| W2-K08 | PASS | isolation | facility A2 cannot act on facility A's task (404) |  |
| W2-F04 | PASS | isolation | another organisation cannot download it (404) |  |
| W2-I03 | PASS | roles | nurse cannot mark a report reviewed (clinician only) | HTTP 403 Only a clinician can do this. |
| W2-I05 | PASS | validation | an unknown step is refused (404/422) | HTTP 404 Not found |
| W2-B02 | PASS | roles | ASHA cannot enter a clinician finding (403) | HTTP 403 Only a clinician can do this. |
| W2-X02 | PASS | roles | nurse cannot transcribe/confirm (clinician only) | HTTP 403 Only a clinician can do this. |
| W2-L03 | PASS | isolation | another organisation's list does not include it |  |
| W2-E01 | PASS | roles | nurse cannot create a referral (clinician chooses destination/urgency) | HTTP 403 Only a clinician can do this. |
| W2-N02 | PASS | isolation | another organisation cannot read it (404) |  |
| W2-H02 | PASS | roles | coordinator cannot choose the referral site (clinician only) | HTTP 403 Only a clinician can choose the referral site. |
| W2-H06 | PASS | public | public urgent-help page by facility (no sign-in) | HTTP 200 |
| W2-H07 | PASS | privacy | public urgent help never returns patient data |  |
| W2-C01 | PASS | consent | a grant without the mother's consent is refused | HTTP 422 Record that the mother gave this consent herself, in front of you. |
| W2-C02 | PASS | grant | staff record a caregiver grant with consent and verification | HTTP 201 |
| W2-C03 | PASS | revoke | revoke with a reason; grant kept as history | HTTP 200 |
| W2-C04 | PASS | isolation | another organisation cannot list the grants (404) |  |
| W2-Z02 | PASS | roles | ASHA cannot record the clinical assessment (403) | HTTP 403 Only a doctor, nurse or ANM can record the clinical assessment. |
| W2-Z05 | PASS | disabled | a disabled account cannot join the care team (422) | HTTP 422 Choose a asha who works at this facility. |
| W3-P02 | PASS | consent | no consent: a reminder is refused (409) | HTTP 409 Record her consent to WhatsApp messages first (Contact preferences). |
| W3-P05 | PASS | isolation | another organisation cannot read the preferences (404) |  |
| W3-F08 | PASS | isolation | another organisation cannot see the failures queue (404) |  |
| W3-O01 | PASS | opt-out | staff record an opt-out | HTTP 200 |
| W3-O02 | PASS | opt-out | a message queued before the opt-out is blocked at send time | BLOCKED/OPTED_OUT |
| W3-O03 | PASS | opt-out | new messages are refused after opt-out (call instead) | HTTP 409 She has opted out of messages. Call her instead. |
| W3-N03 | PASS | roles | unlinked messages are visible to the coordinator, not to an ASHA | coord 1 / asha 0 |
| W3-N04 | PASS | identity | linking requires a recorded identity check (422 without) | HTTP 422 [{'type': 'missing', 'loc': ['body', 'identity_check'], 'msg': 'Field required', … |
| W3-N05 | PASS | identity | coordinator links it after a call-back check | HTTP 200 |
| W3-N06 | PASS | ownership | assign an owner and backup | HTTP 200 |
| W3-N11 | PASS | isolation | another organisation cannot open the item (404) |  |
| W3-M03 | PASS | media | another organisation cannot download it (404) |  |
| W3-O04 | PASS | opt-out | an inbound STOP is accepted | HTTP 200 |
| W3-O05 | PASS | opt-out | inbound STOP from a SHARED phone opts out the person(s) on that number | opted_out=True (the number is shared by two synthetic mothers; behaviour per F020 is recor… |
| W4-B01 | PASS | roles | ASHA cannot record a birth (403) |  |
| W4-B02 | PASS | isolation | facility A2 / org B cannot record it (404) |  |
| W4-C03 | PASS | isolation | registering a child at another organisation's facility is refused (404) |  |
| W4-D01 | PASS | roles | nurse, coordinator and ASHA cannot discharge (doctor decision) |  |
| W4-L03 | PASS | scope | only twin A's message is BLOCKED; pregnancy, mother and twin B stay QUEUED | {'preg': 'QUEUED', 'mom': 'QUEUED', 'a': 'BLOCKED', 'b': 'QUEUED'} |
| W4-L09 | PASS | confirm | nurse cannot confirm the outcome (doctor only) |  |
| W4-L12 | PASS | lift | nurse cannot resume messages (403) |  |
| W4-F04 | PASS | owners | a disabled account cannot own a contact (422) |  |
| W4-T02 | PASS | roles | an ASHA cannot start a transfer (403) |  |
| W4-T03 | PASS | cross-org | transfer to another organisation is refused (422) | HTTP 422 Choose another facility of your organisation. |
| W4-T05 | PASS | pending | while pending: sender keeps access; receiver cannot open the record |  |
| W4-T07 | PASS | roles | an A2 ASHA who is not the named owner cannot accept (403) |  |
| W4-T11 | PASS | access | after acceptance: receiver opens the child; the sender cannot |  |
| W4-R01 | PASS | roles | nurse cannot record a readmission (403) |  |
| W4-P01 | PASS | routing | a concern cannot be routed to an ASHA (422) | (concern content withheld) |
| W4-P03 | PASS | privacy | the ASHA (not the owner) sees only a hidden count, never the text | (concern content withheld) |
| W4-N01 | PASS | roles | ASHA and coordinator cannot record or read FP notes (403) |  |
| W5-P01 | PASS | roles | nurse and coordinator cannot approve the child plan (403) |  |
| W5-V03 | PASS | verify | ASHA cannot verify (403); verbal evidence refused (422); nurse verifies with the card | 403/422/200 |
| W5-V05 | PASS | given here | ASHA cannot record 'given here' (403); a vaccinator can (verified on entry); keyed retry returns the same dose |  |
| W5-R01 | PASS | create | ASHA cannot refer (403); doctor refers; keyed retry returns the same referral |  |
| W5-R03 | PASS | isolation | another organisation cannot read or write the child's care (404) |  |
| W5-G01 | PASS | claim | a claimed guardian is UNVERIFIED; no phone is taken |  |
| W5-G02 | PASS | access | an unverified guardian may not see the child's record |  |
| W5-G03 | PASS | verify | an ASHA cannot verify (403) |  |
| W5-G04 | PASS | verify | coordinator verifies with evidence; access for granted scopes only |  |
| W5-G05 | PASS | revoke | revocation removes access immediately; the link is kept as history |  |
| W5-G06 | PASS | isolation | another organisation cannot list or check guardians (404) |  |
| W5-C02 | PASS | roles | an ASHA cannot prepare content (403) |  |
| W5-C03 | PASS | publish | an unapproved draft cannot be published (409) |  |
| W5-C05 | PASS | approve | a coordinator cannot approve (clinician only, 403) |  |
| W5-C06 | PASS | public | approved but unpublished is not public (404) |  |
| W5-C07 | PASS | public | published content is public with the documented cache limit (max-age 3600) | public, max-age=3600 |
| W5-C10 | PASS | isolation | organisation B cannot list organisation A's content (404 via facility) |  |
| W5-C11 | PASS | public | a malformed or unknown public link is 404 |  |
| W5-S03 | PASS | identity | another worker replaying someone else's operation id gets 404 |  |
| W5-S05 | PASS | conflict | an ASHA cannot see the conflict queue (403) |  |
| W5-S10 | PASS | validation | a mother's visit cannot carry child measurements (422) |  |
| W5-E01 | PASS | close | nurse cannot close the pregnancy record (403) |  |
| X-R01 | PASS | health | GET /health (no sign-in) is 200 and reveals nothing |  |
| X-R05 | PASS | isolation | those lists are 404 for another organisation |  |
| X-B03 | PASS | validation | a stillbirth cannot be given a child record/name (422) |  |
| X-B05 | PASS | wrong subject | an episode id used as a child id is 404 (no cross-subject confusion) |  |
| X-S01 | PASS | revocation | disabling an account ends access on the very next request (active session) | 200 -> 401 |
| X-S02 | PASS | revocation | revoking a membership removes record access on the next request (no cached permissions) | 200 -> 404 |
| X-M04 | PASS | pause follows the subject | the receiving facility also cannot queue messages about the paused child (409) | HTTP 409 Messages about this are paused after a reported loss. |
| X-P01 | PASS | server log | the API server log contains no synthetic names, notes or concern text | names=0 notes=0 |
| X-P02 | FAIL | server log | phone numbers in access-log query strings (people search by phone) | 3 occurrence(s) — pre-existing design (GET /people?phone=); known risk R-1 |
| X-P03 | PASS | server log | no unhandled exception (traceback) in the API log during the campaign | tracebacks=0 |

### Browser (device-side data and session)

| ID | Status | Behaviour | Evidence |
|---|---|---|---|
| UI-A03 | PASS | a protected page without a session redirects to sign-in |  |
| UI-D04 | PASS | a coordinator sees that only a clinician can record a discharge (no discharge form offered) | screenshots/D04-coordinator-discharge.png |
| UI-E01 | PASS | doctor signs in |  |
| UI-E02 | PASS | doctor is offered 'Record discharge' on the child page | screenshots/E02-doctor-discharge.png |
| UI-E03 | PASS | doctor is offered 'Approve a plan' on the child care tab | screenshots/E03-doctor-plan.png |
| UI-F03 | PASS | direct URL to another facility's record shows a not-found state (no data) | screenshots/F03-direct-url-denied.png |
| UI-H02 | PASS | public urgent-help page renders without sign-in | screenshots/H02-urgent-help.png |
| UI-O03 | PASS | service-worker cache holds only the app shell (no /api/ responses, no patient data) | 10 entries e.g. /, /index.html, /assets/FieldVisits-B4h0lOry.js, /assets/noto-sans-latin-5… |
| UI-O05 | PASS | IndexedDB caseload copy is minimal (id, label, subject name, date, version) and keyed to one user | [{"owner":"bdf0f9e1-25ea-496c-a0a9-cdf3d73d134b","n":7,"keys":["contact_id","label","subje… |
| UI-S03 | PASS | signing out with an unsent draft shows the warning, then deletes this user's local drafts | unsent=1 warned=true left=0 dialog="1 visit draft(s) on this phone were not sent. Signing … |
| UI-S04 | PASS | the next user (ANM) on the same browser sees no drafts from the previous user | screenshots/S04-next-user.png |

## Privacy findings

| ID | Finding | Status |
|---|---|---|
| D-03 | Phone numbers appear in the API access log because people search uses `GET /people?phone=…` (pre-existing design, R-1) | OPEN — needs a decision |
| D-06 | A sync in flight at sign-out wrote a synced draft (subject name, outcome note) back into IndexedDB after the sign-out deletion; it survived into the next user's session | FIXED and re-verified in the browser |
| R-2 (known) | Offline drafts and the minimal caseload sit unencrypted in IndexedDB until sign-out | Unchanged; device rules await tech-lead approval (T016) |
| X-P01 | API log contains no synthetic names, notes or concern text | PASS |
| UI-O03 | Service-worker cache holds only the app shell (no `/api/` responses) | PASS |
| UI-O05 | IndexedDB caseload copy holds only id, label, subject name, planned date, version, keyed to one user | PASS |
