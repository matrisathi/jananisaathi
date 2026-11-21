# Messaging reliability fixes: RELIABILITY-01, RELIABILITY-02

**No real WhatsApp message was sent.** No live credentials, real recipients, production webhook URLs or patient data were used. All provider traffic in tests goes to an in-process fake or to an `httpx.MockTransport` on a reserved `.invalid` host.

---

## RELIABILITY-01: early delivery callback was lost (audit P1-7)

### Failure mechanism
The worker (`outbox.process`) does three things in order:
1. It commits the row as `SENDING`.
2. It calls the provider **outside any transaction**.
3. In a new transaction, it stores `provider_message_id` and sets `SUBMITTED`.

Meta can POST a `sent` / `delivered` / `read` / `failed` status for that ID **between steps 2 and 3**. In that window:
- `inbound.handle_webhook` first inserted the dedupe key `status:{id}:{status}` into `inbound_event` (committed with the webhook).
- It then called `outbox.apply_status`, which found no row with that ID and returned `None`.

The status was dropped, and because the dedupe key was already stored, a provider redelivery was also discarded. The message stayed `SUBMITTED`. A dropped `failed` also meant **no call-instead task**, which is the safety-relevant part.

A second weakness: `apply_status` matched on `provider_message_id` alone, from any channel.

### Fix (no redesign of the messaging system)
- **New table `pending_delivery_status`** (migration `a6e9d4b2c8f1`), bound to the channel the webhook was addressed to.
  - Columns: `channel_id` (FK), `provider_message_id`, `status`, `occurred_at`, `received_at`.
  - Constraints:
    - `UNIQUE(channel_id, provider_message_id, status)`, so at most 4 rows per ID
    - `CHECK status IN ('sent','delivered','read','failed')`.
  - It holds no message text and no phone number. The app role has SELECT/INSERT/UPDATE/DELETE on it; `tests/test_db_grants.py` lists it.
- **`outbox.apply_status(db, pid, status, at, channel_id=None)`**:
  1. It validates the status and the ID length (≤128).
  2. It takes `pg_advisory_xact_lock(ns, hashtext(pid))`.
  3. It matches only on the given channel.
  4. If nothing matches, it inserts a held row (`ON CONFLICT DO NOTHING`) instead of dropping the status.
- **`outbox.process` step 3**: when the result is `SUBMITTED`, the worker takes **the same advisory lock** before storing the ID, then calls `reconcile_pending`. That function applies the held statuses in `occurred_at` order through the existing forward-only transition rules, and deletes them.
- **Race closure**: the lock serialises the webhook's "look up, else hold" against the worker's "store, then reconcile". After either transaction commits, the other sees its effect (READ COMMITTED gives each statement a fresh snapshot after the lock). A callback is therefore always either applied directly or picked up by the reconcile.
- **Bounded**:
  - Held rows that never match are deleted by `purge_stale_pending` at the start of every worker `claim()`, after `PENDING_STATUS_TTL` (7 days).
  - No polling loop or retries were added.
- **Input hygiene in `handle_webhook`**:
  - Statuses with an empty or overlong ID, or an unknown status value, are ignored **before** the dedupe insert. They leave no event row and no held row.
  - The channel id is always passed.
- **Unchanged**:
  - the existing transition semantics (forward-only, `failed` always wins and creates the call-instead task)
  - opt-out, consent and send-time checks
  - the never-resend guarantee
  - the outbox lease logic.
- **Logging**: one INFO line, *"delivery status held until the message is recorded"*. It contains no ID, number or content.

### Regression tests: `tests/test_delivery_callback_race.py`
All go through the **signed webhook route** with synthetic payloads.

| Requirement | Test |
|---|---|
| Callback after persistence | `test_callback_after_the_message_is_recorded_applies_directly` |
| Callback before persistence, deterministic reproduction (the fake provider posts the webhook *before returning* from send), for sent / delivered / read / failed (incl. call-instead task) | `test_callback_before_the_message_is_recorded_is_held_then_applied[…]` (4 cases) |
| Duplicate callback / provider replay of a held status | `test_a_held_callback_replayed_by_the_provider_is_not_applied_twice` |
| Multiple + out-of-order + idempotent replay after the race | `test_duplicate_and_out_of_order_callbacks_after_the_race` |
| Unknown provider ID: held, bounded (one per status), expires; reconciliation runs in the worker | `test_unknown_provider_id_is_held_bounded_and_expires` |
| Invalid payloads (missing/empty/overlong id, empty/unknown/injection-like status, bad timestamp) | `test_invalid_callbacks_change_nothing_and_are_not_held[…]` (7 cases) |
| Callback for another org's message (via another org's channel) cannot change it | `test_callback_on_another_organisations_channel_cannot_touch_this_message` |
| Held callback reconciles only onto its own message | `test_held_callback_is_reconciled_only_onto_its_own_message` |
| Unknown channel holds nothing | `test_unmatched_webhook_for_an_unknown_channel_holds_nothing` |
| Real concurrency: webhook thread and worker commit interleaved (5 rounds) | `test_concurrent_callback_and_worker_commit_never_lose_the_status` |
| No message content or numbers in logs | `test_logs_do_not_contain_message_content_or_numbers` |

Mutation check: with `reconcile_pending` disabled, 5 of the 6 race tests fail. The one that passes is the `sent` case, whose expected state equals the pre-fix state.

### Residual
- If the provider times out (`UNKNOWN`), the worker never learns the ID, so held callbacks for it expire after 7 days. The message stays `UNKNOWN` for a person to reconcile, as before. Matching by ID was never possible in that case.
- Two **concurrent** webhook deliveries that carry the same two IDs in opposite order can deadlock on the advisory locks. PostgreSQL aborts one, it returns 500, and Meta redelivers. Nothing is lost. Sorting lock acquisition per request would remove this; it was left out to keep the change minimal.
- Verified only against the fake provider and synthetic webhooks. The real Meta callback timing has never been observed (no provider, D06).

---

## RELIABILITY-02: real adapter had no tests (audit P1-5)

### Seam
`MetaCloudProvider.__init__` already accepts `client: httpx.Client`, so **no production change was needed**. Tests inject `httpx.Client(transport=httpx.MockTransport(...))`. Base URL is `https://graph.provider.invalid/v21.0`, token and numbers are synthetic.

### Tests: `tests/test_meta_cloud_provider.py`
| Area | Coverage |
|---|---|
| Request construction | Template payload incl. components, template without parameters, text payload with `preview_url=False`, URL `/{phone_number_id}/messages`, base-URL slash normalisation |
| Auth header | `Authorization: Bearer <token>` on sends and both media steps; token absent from `repr`/`str` |
| Response parsing | Message id extraction, numeric id coerced to string, six malformed success bodies → `ProviderUnknownOutcome` (never treated as sent, never retried) |
| Rate limit / unavailable | 429, 503 → `ProviderTransientError` (retryable) |
| Server errors | 500/502/504 → `ProviderUnknownOutcome` (not retried: may have been accepted) |
| Auth / request errors | 401, 403, 400, 404 → `ProviderPermanentError` with only status and provider code. Provider error text that echoes the token and number is **not** propagated |
| Network | `ConnectError`, `ConnectTimeout` → transient; `ReadTimeout`, `WriteTimeout`, `RemoteProtocolError` → unknown outcome |
| Timeouts | Default client has connect 5 s / read 15 s |
| Media | Two-step download with token, declared-too-large refused **before** fetching, actual-too-large refused, missing URL, lookup refused, file fetch 500, network errors |
| Config | `build_provider` refuses when disabled or token missing (no secret in message); returns the real adapter when configured, sending nothing |
| Interface | Real adapter and `FakeProvider` both satisfy `MessagingProvider` |
| Webhook signature | Valid HMAC, wrong secret, tampered body, missing/empty header, wrong algorithm prefix |
| Redaction | Every error asserted to exclude token, recipient, body text |

Opt-out and consent safeguards sit in `outbox.check_at_send_time`, not in the adapter. They remain covered by the existing `test_messaging_outbox.py` and `test_messaging_inbox.py`, which still pass.

### Observations (not changed; for review)
- `download_media` reads the whole body when Meta omits `file_size`, and only then checks the size (audit P2-6). This is tested as current behaviour; streaming with a cap would be the fix.
- The adapter trusts the media `url` host returned by the lookup. If that response were ever forged, the bearer token would be sent to an arbitrary host. Consider allow-listing provider media hosts.
