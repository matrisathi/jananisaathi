# Week 4 (SG4) review checklist: clinical, product, privacy, security, human

- **Gate status:** SG4 is **READY FOR REVIEW**. It is **not accepted**: acceptance needs the doctor, the paediatric reviewer and the tech lead (Gates sheet).
- **Built at risk:** SG1–SG3 are not yet accepted.

## Clinical review (doctor: M031; paediatric reviewer)
| # | Item | Where | Decision needed |
|---|---|---|---|
| C1 | Birth, outcome and twin event meaning (one record per live-born baby; stillbirth has no child record) | `app/models/birth.py`, `BirthIn` | Approve the event meaning (F021) |
| C2 | Discharge is a clinician's decision. Who counts as "clinician" for discharge: currently **doctor only** (`RECORD_DISCHARGE` in CLINICAL) | `permissions.py` | Confirm, or extend to nurse/ANM |
| C3 | Discharge instructions are free text plus a version reference. **No approved instruction set exists** | Discharge card ("wording is the clinician's") | Provide approved instructions per subject (F023) |
| C4 | Loss kinds: miscarriage, termination, stillbirth, neonatal death, unknown. Confirmation by a doctor | `LossKind`, `confirm_loss` | Approve the kinds and the confirmation step (F026) |
| C5 | Loss wording and any post-loss message: **all placeholder**. The app sends nothing new after a loss | `sg4.loss.*` strings | M031: approve or replace the wording |
| C6 | Which messages are "incompatible" after a loss: the pregnancy's (antenatal) and the lost child's. The mother's own care continues | `M026-pause-transfer.md` | Confirm (F026) |
| C7 | A recorded stillbirth automatically starts a pregnancy-level pause | `record_birth` | Confirm |
| C8 | Readmission/special care is recorded as supplied by the clinician; doctor only | `RECORD_READMISSION` | Confirm (F028) |
| C9 | Postnatal contact schedule: **not generated**. Dates are entered from the local approved schedule (placeholder) | Contacts card | Provide the approved schedule (48 h / 7–14 d / 6 wk listed in the plan are not encoded) |
| C10 | Private concern categories and safe-contact choices; routing to a coordinator or clinician | `ConcernCategory`, `SafeContact` | Approve (F025); after-hours instructions are still open |
| C11 | Family-planning note: administrative text, clinical-care roles only | FP card | Approve |

## Product decisions
| # | Item | Current behaviour |
|---|---|---|
| P1 | Transfer only within one organisation | Cross-organisation transfer is refused (it would need a sharing policy) |
| P2 | Who may accept a transfer | The named receiving owner, or a coordinator, doctor, nurse or ANM at the receiving facility |
| P3 | On acceptance, what moves | Open tasks, planned contacts and the subject's facility; for a mother, also open appointments and open referrals. Closed work, dates and sources stay |
| P4 | Lifting a pause re-queues nothing | Staff decide what to send afresh |
| P5 | Episode-level loss: the episode stays open | Closing is a separate clinician action (Week 5 close endpoint) |

## Privacy
- Audit metadata holds ids, categories and counts only. Names, notes, loss narrative and concern text are never recorded (tested).
- There is no narrative field for a reported loss.
- A private concern is visible only to its routed owner and to coordinators and clinicians. Others see a count of hidden concerns.
- Incoming-transfer list shows the subject's name, facilities and counts. The record opens only after acceptance.
- Errors (422) never echo submitted values (pre-Week-4 F4 applies to all new endpoints).

## Security and access (tech lead)
| # | Check | Evidence |
|---|---|---|
| S1 | Every endpoint resolves the record's facility on the server and checks live membership; an organisation id in a request is never trusted | Router code; cross-org 404 tests |
| S2 | **New capabilities (21 Nov):**<br>• CLINICAL: discharge, confirm outcome, readmission, lift pause;<br>• CLINICAL_CARE: FP note;<br>• new FACILITY_CARE group (not ASHA): record birth, transfer, read others' concerns;<br>• EVERYDAY: report loss, follow-up, record concern | `permissions.py`, `test_permissions.py` |
| S3 | New tables have explicit grants; nothing is deleted by the app role | `test_db_grants.py` |
| S4 | Pause enforced at queue time, at pause start (row locks) and inside the send transaction | `test_sg4_birth.py` AT17 tests |
| S5 | Transfer accept/decline/cancel lock the row; acceptance is idempotent | AT18 tests |
| S6 | Migration `1a2b3c4d5e01` is additive. `care_task.episode_id` becomes nullable with a one-subject check | Round trip on a disposable DB |

## Human sign-offs required before SG4 acceptance
- [ ] Doctor (M031): C1–C11
- [ ] Paediatric reviewer: newborn workflow (C1, C2, C9)
- [ ] Tech lead: S1–S6, `M026-pause-transfer.md`
- [ ] Manager: P1–P5; book week-7 field users (M030)
- [ ] Tester (M032): run `docs/delivery/test-scripts/SG4.md` on staging
