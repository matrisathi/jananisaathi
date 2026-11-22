# SG4 manual test script: birth and early postpartum

**Rules:**
- Synthetic data only. Never use a real name, phone number or record.
- Messages go only to the simulator or the test provider. No live WhatsApp.

**Automated equivalents:** `apps/api/tests/test_sg4_birth.py` (28 tests).

**Setup:**
- Run the local API and web app on a disposable local database.
- Seed with `seed_dev` and `seed_registration_demo`.
- You need two facilities of one organisation (A and A2), plus another organisation B.
- For a second facility, use the admin screen: "Add facility", then grant a nurse there.

| # | AT | Step | Expected |
|---|---|---|---|
| 1 | AT15 | As a nurse, open a registered mother → **Birth and after** → *Record the birth*. Add two live-born babies (placeholder names) | Two children are listed, each with its own page |
| 2 | AT15 | Open baby A → *Edit*. Change the name; set the date to *Unknown* | Baby A changes. Baby B and the mother are unchanged, and "Date not known" is shown (no invented date) |
| 3 | AT15 | Record a birth with date precision *Unknown* | No date is stored or shown |
| 4 | AT16 | As a doctor, record the mother's discharge (yesterday), then baby A (today) | Each card shows only its own discharge. Baby B shows "Not discharged" |
| 5 | AT16 | As a nurse or coordinator, try to discharge baby B | Refused: "Only a clinician…" |
| 6 | AT16 | Look at the discharge form | There is no measurement or checklist field. The note says no metric can clear a discharge |
| 7 | AT17 | With a channel set up and consent recorded: queue an appointment reminder (pregnancy), a mother contact reminder, and a reminder for each twin | Four messages are queued |
| 8 | AT17 | As an ASHA, on baby A → *Report a loss* (neonatal death, from family) | The pause shows "1 waiting message was stopped". The other three messages are still queued |
| 9 | AT17 | Run the worker (`python -m app.scripts.messaging_worker --once` with the simulator) | Three messages are sent. Baby A's message stays blocked and is not in "message failures" |
| 10 | AT17 | Report the same loss again | The same report is returned; there is no second pause |
| 11 | AT17 | As a doctor: *Review this report* → confirm. Then *Resume future messages* | The outcome is confirmed and the pause stays until resumed. Messages paused earlier stay blocked |
| 12 | AT18 | On the mother → *Start a transfer* to facility A2, naming the A2 nurse | The transfer is pending. The sender keeps the record. A2 sees it under **Transfers** (name and counts only) and cannot open the record |
| 13 | AT18 | As the A2 nurse → *Accept* | Open tasks and planned contacts move to the A2 nurse with their dates kept. Closed tasks stay. Facility A can no longer open the record |
| 14 | AT18 | Try transferring to organisation B | Refused (only facilities of the same organisation) |
| 15 | AT18 | As a doctor, record a readmission for baby A after the discharge | The earlier discharge is still shown unchanged |
| 16 | AT29 | **Children** → *Add an existing child* with an unknown birth date and no mother | Saved with no episode, no mother and no date. Nothing is invented |
| 17 | F024 | Plan a mother contact and a baby contact. Mark the mother's *missed*; complete the baby's | One follow-up task appears for the mother's contact only. The baby's shows done |
| 18 | F025 | As an ASHA, record a private concern routed to the coordinator | The ASHA sees "1 concern routed to someone else"; the coordinator sees the text |
| 19 | W4-B3 | As a nurse, add a family-planning note; as an ASHA, try to open the notes | The nurse can; the ASHA is refused |

**Evidence:**
- Record the SHA, date, tester and pass/fail per row.
- Screenshots must show synthetic data only.
