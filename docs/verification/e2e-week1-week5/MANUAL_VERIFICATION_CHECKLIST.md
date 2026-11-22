# Manual verification checklist

_For a human reviewer. Use synthetic data only, on a local or approved test environment. Never use real patients, a live WhatsApp provider or a shared database._

These items could not be verified automatically in this campaign, or they need a human to judge them. Tick each item only after doing it, and record the date, the device, the build and the result.

## M-1: Offline reload on a real low-end Android phone (AT20; D-05)

**Status in this campaign:** FAIL in desktop Edge (D-05). NOT TESTED on a real device.

1. Build the web app (`npm run build`) and serve it over HTTPS, or open it on `localhost` through `adb reverse`. A service worker needs a secure context.
2. On the phone (Chrome for Android, low-end device), sign in as a synthetic ASHA who has assigned visits.
3. Open **Field visits**. Wait until "My assigned visits" lists the visits.
4. Turn on **Airplane mode**.
5. **Reload the page** (pull to refresh), and also close and reopen the tab.
6. Expected (per the design): the app opens on Field visits, shows the "No network" banner, and you can draft a visit.
7. Actual today (D-05): expect the sign-in page. Record what you see.
8. Without reloading: open Field visits online, then turn on Airplane mode. Draft a visit and save it on the phone. It must show as not sent.
9. Turn Airplane mode off. The draft must change to **Sent** without any action.
10. Press **Send now** again. On the server, the visit must be completed exactly once (one row per operation id in `sync_operation`).
11. Note the time to load and the memory use on the low-end device.

## M-2: Sign-out on a shared phone (D-06 re-check on a device)

1. Draft a visit offline. Reconnect, and **immediately** tap Sign out while it is sending.
2. Accept the warning.
3. Sign in as a different synthetic user (an ANM). Field visits must show **no drafts**.
4. Optional, with remote DevTools: Application → IndexedDB → `matrisathi-field` → `drafts` must be empty.

## M-3: Visual and language review

1. Walk through each page at 375 px and at desktop width. Use the screenshots in `evidence/screenshots/` as the baseline.
2. Check every visible label for clarity in English. Check translations, if enabled, with a native speaker.
3. Check that no clinical interpretation, diagnosis, risk score or threshold appears anywhere (the content and care-plan pages included).

## M-4: Accessibility

1. Use the keyboard only: sign in, register a mother through the wizard, record a birth, draft a field visit.
2. Use a screen reader (TalkBack on Android, or NVDA/Narrator on Windows): the page titles, form labels and error messages ("This is required.") must be announced.
3. Check that colour contrast meets WCAG AA (offline/online banners, status chips).

## M-5: Forms exercised only through the API

The API covered these (see the traceability matrix). A human should submit each through the UI once and confirm that the result appears:

- Care-plan edit and publish.
- Appointment reschedule.
- Each task action.
- File upload (synthetic PDF).
- Investigation, observation and prescription entry.
- Referral lifecycle.
- Birth-plan barriers.
- Caregiver grant and revoke.
- Handover.
- Each transfer action (request, accept, decline).
- Readmission.
- Concern routing.
- Family planning.
- Child plan approval.
- Dose verify and correct.
- Milestones.
- Child referral.
- Guardian claim and revoke.
- Content publish and withdraw.
- Conflict resolution (apply / discard).

## M-6: Policy decisions to record (not tests)

- [ ] **D-03:** the chosen way to keep phone numbers out of logs.
- [ ] **D-05:** the chosen offline start-up behaviour (offline identity, accept the limitation, or offline unlock). Then re-run M-1.
- [ ] **T016 / R-2:** the device-data rules for unencrypted IndexedDB drafts.

## M-7: Things this campaign could not do

Each of these needs a separate, authorized activity:

- live WhatsApp provider sends;
- staging or CI database runs;
- the 12 content packages' real content;
- load testing.
