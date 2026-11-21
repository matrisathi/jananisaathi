# D16: Structured maternal registration

**Status:** Decided by the developer, 15 Nov 2026. **Needs:** doctor sign-off on the dating rule (D05 packet, question 10) and on the risk-status values; manager awareness of the role change.

The single registration form was replaced by a six-step workflow that creates the mother's profile, her pregnancy episode, and a structured baseline (pregnancy, obstetric, medical and family history, optional initial clinical assessment, care team). Four points touched the clinical boundaries in `CLAUDE.md` and were decided before building:

| # | Question | Decision | Why |
|---|---|---|---|
| 1 | Calculate EDD, gestational age and trimester? | **Yes, provisional.** EDD = LMP + 280 days (exact LMP only); gestational age from the LMP, else from the EDD; trimester 1st < 14w0d, 2nd 14w0d–27w6d, 3rd ≥ 28w0d. Always labelled "calculated from LMP – provisional until a clinician confirms". A recorded EDD is kept as recorded (basis REPORTED or CLINICAL). Corrections supersede; the original stays in the history. | Standard dating arithmetic saves staff error-prone manual sums. It is not a risk score or interpretation. The rule still goes to the doctor (D05 Q10). |
| 2 | High-risk pregnancy status | **Doctor records it.** Values: Not assessed, Low risk, High risk, Requires further evaluation. Only `SET_RISK_STATUS` (doctor). Never calculated, suggested or defaulted by the app. Append-only history with who and when. | A clinician's documented judgement, not a computed score, so exclusion G01 (risk scores) is respected. |
| 3 | Who records the initial assessment and sees sensitive results | **Doctor, nurse and ANM** (`RECORD_INITIAL_ASSESSMENT`, `VIEW_SENSITIVE_RESULTS`). Coordinators and ASHAs register everything else; Step 5 is shown to them as "to be completed by clinical staff". HIV, syphilis and hepatitis B results, and lifestyle answers, are withheld from other roles. | Matches how antenatal registration is done; keeps sensitive data with clinical staff. Replaces "doctor only" for these two capabilities until the doctor's M008 answers. |
| 4 | Profile photograph | **Not collected.** | Not in the approved spec; privacy risk on shared or lost devices. Can be added later through private file storage with recorded consent. |

## Other rules built in

- "Not asked / not assessed" (empty) is distinct from "Unknown" in every yes/no/unknown answer.
- Phone is optional and never an identity; two people may share a number. Aadhaar is not collected; ABHA and RCH/MCTS IDs are optional.
- History that belongs to the mother (previous pregnancies, conditions, medications, allergies, family history, lifestyle) is person-level and kept across pregnancies; pregnancy details, obstetric summary, assessment, tests, risk status and care team belong to the episode.
- A mother with an ACTIVE pregnancy never gets a second one (409 with the existing record).
- Drafts are stored on the server, private to their author, and cleared when completed or discarded — never in the browser.
- Wellbeing is a yes/no concern with a note for a person to follow up. No screening score (G07).
- Measurement ranges only catch typing mistakes; nothing is coloured or flagged.

## Not built in this change

- Uploading previous pregnancy documents and the ultrasound report from inside the wizard (the existing Reports panel accepts them after registration).
- Editing person-level history after registration (new entries can be added at the next registration; corrections need a follow-up task).
