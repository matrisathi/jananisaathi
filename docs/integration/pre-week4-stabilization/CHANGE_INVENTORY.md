# Change inventory: pre-Week-4 stabilization (F1–F5)

**Baseline:** `integration/w1-w3-consolidation` @ `7012a9f`
**State:** all changes are in the working tree, uncommitted.

**Not changed by this patch:**
- No migration, model, dependency, frontend or Week 4–5 code.
- No change to the database-target guard itself.
- No change to the account provisioning policy.
- No clinical rule.

## Production code
| File | Finding | Change |
|---|---|---|
| `apps/api/app/core/validation_errors.py` | F4 | **What 422 responses now carry:**<br>• `input` is **always** replaced by `[redacted]` (key kept, so the shape is unchanged).<br>• `ctx` keeps numbers and booleans, plus the schema-defined strings `expected` and `pattern`. Textual `ctx` (e.g. `error`) is dropped. At secret-like locations only numbers and booleans are kept, as before.<br>• Messages that can quote input get fixed wording (`uuid_parsing`/`uuid_type`).<br>• A message containing any submitted free-text value of 4+ characters is replaced by "Invalid value" (defence in depth).<br>**New handler** `internal_validation_exception_handler`: response-model or in-endpoint `ValidationError` → plain 500 `Internal Server Error`, logged as route template + `loc:type` only. |
| `apps/api/app/main.py` | F4 | Registers the new handler for `ResponseValidationError` and pydantic `ValidationError`. The 422 handler registration is unchanged. |
| `apps/api/app/api/routers/registration.py` | F2 | **Draft access (`_my_draft`):**<br>• Uses `require_facility_membership` (scope noted server-side from the draft's facility) and returns the caller's roles.<br>• A non-author gets 404, audited as DENIED `not_author`. The event is scoped to the draft's organisation only if the caller belongs to it (existing `note_same_organization_denial`).<br>• An author who lost membership gets 404, audited as DENIED `not_authorized`.<br>**New audit events** through the existing `audit_service.record_event` (via `_draft_audit`):<br>• `registration.draft_list` (metadata `count` only; DENIED on refusal)<br>• `registration.draft_read`<br>• `registration.draft_update`<br>**Changed audit events:**<br>• `registration.draft_discard` is now scoped.<br>• `registration.draft_save` is unchanged apart from going through the helper.<br>**`update_draft`** re-checks `REGISTER_MOTHER` (403 + DENIED audit).<br>No label, answers or other draft content is ever put in audit metadata. |
| `apps/api/app/api/routers/registration.py` | F3 | `_assignment_ids` requires the assigned `StaffUser` to exist **and be active** before checking live membership and fitting role at the episode's facility. It answers with the same 422 wording as other unsuitable choices, so the account's state is not disclosed. This applies to both `POST /registrations` and `PUT …/care-assignment`. |

## Tests
| File | Finding | Change |
|---|---|---|
| `apps/api/tests/test_pre_week4_stabilization.py` (new, DB) | F1–F4 | 15 test functions / 19 cases:<br>• **F1 trends:** org A/B data isolation; event scope; admin-view visibility; another org's audit returns 404.<br>• **F1 registration:** scope from the server even with a spoofed `organization_id` in the body; cross-org refusals unscoped (policy characterization); same-org refusal scoped.<br>• **F2:** all five draft actions audited, in scope, with no content; non-author / other-org / left-facility refusals audited; update re-check.<br>• **F3:** active ASHA OK; disabled at registration and at later update; other facility, other org, wrong role, revoked membership, unknown id; unauthorized callers (404/403).<br>• **F4:** rejected registration through the real endpoint echoes nothing. |
| `apps/api/tests/test_validation_patient_data.py` (new, no DB) | F4 | 10 payload shapes covering:<br>• model-level, field-level, wrong-type and body-level errors;<br>• the useful parts still present;<br>• enum choices kept;<br>• UUID message fixed;<br>• logs/console clean;<br>• 500 path logged without values;<br>• `app.main` wiring;<br>• the sanitiser unit cases. |
| `apps/api/tests/test_db_target_safety.py` | F5 | An AST scan of every runnable module (`app/scripts/*`, any `__main__` module, `alembic/env.py`). Every module that can open a DB must call `check_entry_point_settings`/`check_runtime_settings` and be listed in `ENTRY_POINTS`. Also adds detector tests on synthetic sources and a discovery sanity check. `ENTRY_POINTS` itself is unchanged. |
| `apps/api/tests/test_validation_error_sanitizing.py` | F4 | Two existing tests asserted that a non-sensitive `input` **is echoed** (`12345`, `"NOT_A_ROLE"`). That was the F11 design, and this task requires the opposite. They now assert `input == "[redacted]"` while `loc`/`type`/`msg`/`expected` stay. This is a stricter assertion, not a weaker one. |

## Documentation
- `docs/integration/pre-week4-stabilization/`
  - `STABILIZATION_REPORT.md`
  - `TEST_EVIDENCE.md`
  - `CHANGE_INVENTORY.md`
  - `REMAINING_RISKS.md`

## Behaviour changes visible to API clients
| Change | Who is affected |
|---|---|
| 422 `detail[].input` is always `"[redacted]"` | Nobody in this repo: the web client never reads `input` (checked by grep) |
| 422 `ctx.error` text removed | Same; `msg` still carries the explanation |
| Invalid UUID message no longer quotes the offending character | Same |
| A disabled account is refused as a care-team member (422) | Staff choosing an assignee. Whether the web team picker lists disabled accounts was **not checked**; the picker was not changed |
| Server-side validation bugs return a handled plain-text 500 instead of an unhandled exception | Logs now hold `loc:type` + route instead of a traceback with values |
