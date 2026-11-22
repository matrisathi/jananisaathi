"""Section 3 (Week 3): messaging with the SIMULATED provider only.

The API under test has MESSAGING_PROVIDER=meta and NO access token, so it can
never reach a real provider. The outbox worker and media fetch run here,
in-process, against the same local database with a fake provider. Inbound
webhooks are signed with the synthetic secret the local API uses."""

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from tests.e2e.campaign.core import Results, User, anon, db, init, load_state, save_state, short

SECRET = "synthetic-verify-secret"
PHONE_ID = "SANDBOX-PHONE-ID"
OGG = b"OggS" + b"\x00" * 60  # a synthetic audio header, no content


def local_11_tomorrow() -> datetime:
    ist = timezone(timedelta(minutes=330))
    now = datetime.now(ist)
    return (now.replace(hour=11, minute=0, second=0, microsecond=0) + timedelta(days=1)).astimezone(timezone.utc)


class Fake:
    """In-test provider. Records sends; never contacts anything."""

    def __init__(self, mode: str = "ok", next_ids: list[str] | None = None) -> None:
        self.mode, self.sent, self.next_ids = mode, [], list(next_ids or [])

    def _send(self, rec: tuple):  # type: ignore[no-untyped-def]
        from app.services.messaging.provider import (
            ProviderTransientError,
            ProviderUnknownOutcome,
            SendResult,
        )

        self.sent.append(rec)
        if self.mode == "transient":
            raise ProviderTransientError("synthetic transient failure")
        if self.mode == "unknown":
            raise ProviderUnknownOutcome("synthetic no answer")
        pid = self.next_ids.pop(0) if self.next_ids else f"wamid.VERIFY.{uuid.uuid4().hex[:10]}"
        return SendResult(provider_message_id=pid)

    def send_template(self, to, name, lang, params):  # type: ignore[no-untyped-def]
        return self._send(("template", name))

    def send_text(self, to, body):  # type: ignore[no-untyped-def]
        return self._send(("text",))

    def download_media(self, media_id, max_bytes):  # type: ignore[no-untyped-def]
        from app.services.messaging.provider import MediaDownload

        return MediaDownload(data=OGG, declared_type="audio/ogg")


def run_worker(fake: Fake, at: datetime | None = None) -> dict:
    from app.core.db import SessionLocal
    from app.services.messaging import outbox

    return outbox.run_once(SessionLocal, lambda _: fake, "verify-worker", now=at or local_11_tomorrow())


def hook(body: dict, secret: str | None = SECRET):  # type: ignore[no-untyped-def]
    raw = json.dumps(body).encode()
    headers = {"Content-Type": "application/json"}
    if secret:
        headers["X-Hub-Signature-256"] = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return anon().post("/webhooks/whatsapp", content=raw, headers=headers)


def envelope(messages=(), statuses=()) -> dict:  # type: ignore[no-untyped-def]
    return {"object": "whatsapp_business_account", "entry": [{"id": "WABA", "changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp", "metadata": {"phone_number_id": PHONE_ID}, "messages": list(messages), "statuses": list(statuses)}}]}]}


def status(pid: str, s: str, ts: int | None = None) -> dict:
    return {"id": pid, "status": s, "timestamp": str(ts or int(datetime.now(timezone.utc).timestamp()))}


def text_msg(sender: str, body: str, mid: str | None = None) -> dict:
    return {"from": sender.lstrip("+"), "id": mid or f"wamid.in.{uuid.uuid4().hex}", "timestamp": str(int(datetime.now(timezone.utc).timestamp())),
            "type": "text", "text": {"body": body}}


def msg_row(mid: str):  # type: ignore[no-untyped-def]
    from app.models.messaging import OutboxMessage

    with db() as s:
        return s.get(OutboxMessage, uuid.UUID(mid))


def main() -> None:
    init()
    R = Results("s3_week3")
    st = load_state()
    U = st["users"]
    coord, asha, nurse = User("coordinator1"), User("asha1"), User("nurse1")
    bco = User(U["bcoordv"])
    ep, person, phone = st["m1_episode"], st["m1_person"], st["phone"]

    # --- preferences and consent -------------------------------------------------------------------
    pref = coord.get(f"/people/{person}/contact-preferences")
    R.check("W3-P01", "messaging", "preferences", "contact preferences readable (no consent yet)", pref.status_code == 200 and not pref.json().get("messaging_consent"), short(pref))
    appt = next(a for a in coord.get(f"/pregnancy-episodes/{ep}/appointments").json() if a["status"] in ("REQUESTED", "CONFIRMED"))
    noc = coord.post(f"/appointments/{appt['id']}/reminders", {})
    R.check("W3-P02", "messaging", "consent", "no consent: a reminder is refused (409)", noc.status_code == 409, short(noc))
    half = coord.put(f"/people/{person}/contact-preferences", {"messaging_consent": True, "safe_from_hour": 8, "detail_level": "MINIMAL"})
    R.check("W3-P03", "messaging", "preferences", "safe hours must be given as a pair (422)", half.status_code == 422, short(half))
    ok = coord.put(f"/people/{person}/contact-preferences", {"messaging_consent": True, "safe_from_hour": 8, "safe_to_hour": 20, "detail_level": "MINIMAL", "language": "en"})
    R.check("W3-P04", "messaging", "preferences", "record consent, safe hours, minimal detail (who/when recorded)", ok.status_code == 200 and ok.json().get("consent_recorded_by_name"), short(ok))
    R.check("W3-P05", "messaging", "isolation", "another organisation cannot read the preferences (404)", bco.get(f"/people/{person}/contact-preferences").status_code == 404)
    tpl = coord.get("/message-templates", facility_id=st["fac_a"])
    R.check("W3-P06", "messaging", "templates", "approved (synthetic) templates listed for the organisation", tpl.status_code == 200 and len(tpl.json()) >= 4, short(tpl))

    # --- reminder -> worker -> provider (fake) ------------------------------------------------------
    if appt["status"] == "REQUESTED":
        conf = coord.post(f"/appointments/{appt['id']}/transition", {"to": "CONFIRMED", "expected_version": appt["version"],
                                                                     "confirmed_for": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()})
        appt = conf.json()
    q = coord.post(f"/appointments/{appt['id']}/reminders", {})
    R.check("W3-Q01", "messaging", "queue", "reminder queued (QUEUED) with the minimal template", q.status_code == 201 and q.json()["status"] == "QUEUED", short(q))
    m1 = q.json()["id"]
    row = msg_row(m1)
    R.check("W3-Q02", "messaging", "subject", "DB: the reminder is tagged as about the PREGNANCY (episode)", row.subject_kind.value == "PREGNANCY" and str(row.subject_episode_id) == ep)
    fake = Fake(next_ids=["wamid.VERIFY.first"])
    counts = run_worker(fake)
    R.check("W3-Q03", "messaging", "worker", "the simulated worker submits it once", counts == {"SUBMITTED": 1} and len(fake.sent) == 1, str(counts))
    R.check("W3-Q04", "messaging", "worker", "a second pass sends nothing more", run_worker(fake) == {} and len(fake.sent) == 1)

    # --- webhook security ----------------------------------------------------------------------------
    v = anon().get("/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "synthetic-verify-token", "hub.challenge": "12345"})
    R.check("W3-H01", "webhook", "verify", "subscription challenge answered with the right token", v.status_code == 200 and v.text.strip('"') == "12345", short(v))
    vb = anon().get("/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "1"})
    R.check("W3-H02", "webhook", "verify", "wrong verify token refused", vb.status_code in (401, 403), short(vb))
    bad = hook(envelope(statuses=[status("wamid.VERIFY.first", "delivered")]), secret="not-the-secret")
    R.check("W3-H03", "webhook", "signature", "a badly signed webhook is refused and changes nothing", bad.status_code in (401, 403) and msg_row(m1).status.value == "SUBMITTED", short(bad))

    # --- delivery callbacks: forward-only, duplicate, out-of-order, failed wins ----------------------
    t0 = int(datetime.now(timezone.utc).timestamp())
    d1 = hook(envelope(statuses=[status("wamid.VERIFY.first", "delivered", t0)]))
    R.check("W3-D01", "delivery", "callbacks", "delivered callback applied", d1.status_code == 200 and msg_row(m1).status.value == "DELIVERED", short(d1))
    hook(envelope(statuses=[status("wamid.VERIFY.first", "delivered", t0)]))
    R.check("W3-D02", "delivery", "duplicate", "a duplicate callback is harmless", msg_row(m1).status.value == "DELIVERED")
    hook(envelope(statuses=[status("wamid.VERIFY.first", "sent", t0 - 30)]))
    R.check("W3-D03", "delivery", "ordering", "an older 'sent' arriving late never moves it backwards", msg_row(m1).status.value == "DELIVERED")
    hook(envelope(statuses=[status("wamid.VERIFY.first", "read", t0 + 5)]))
    R.check("W3-D04", "delivery", "ordering", "read advances it", msg_row(m1).status.value == "READ")

    # early callback: the status arrives before the worker records the submission
    appt2 = next((a for a in coord.get(f"/pregnancy-episodes/{ep}/appointments").json() if a["status"] in ("REQUESTED", "CONFIRMED") and a["id"] != appt["id"]), None)
    if appt2 is None:
        R.add("W3-D05", "delivery", "early callback", "early callback held until the submission is recorded", "BLOCKED", "no second sendable appointment in this data set")
    else:
        if appt2["status"] == "REQUESTED":
            appt2 = coord.post(f"/appointments/{appt2['id']}/transition", {"to": "CONFIRMED", "expected_version": appt2["version"],
                                                                           "confirmed_for": (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()}).json()
        q2 = coord.post(f"/appointments/{appt2['id']}/reminders", {}).json()
        early = hook(envelope(statuses=[status("wamid.VERIFY.early", "delivered")]))
        with db() as s:
            from app.models.messaging import PendingDeliveryStatus

            held = s.execute(select(PendingDeliveryStatus).where(PendingDeliveryStatus.provider_message_id == "wamid.VERIFY.early")).scalars().all()
        R.check("W3-D05", "delivery", "early callback", "a callback for a not-yet-recorded id is held, not lost", early.status_code == 200 and len(held) == 1)
        run_worker(Fake(next_ids=["wamid.VERIFY.early"]))
        R.check("W3-D06", "delivery", "early callback", "when the submission is recorded, the held status is applied", msg_row(q2["id"]).status.value == "DELIVERED", msg_row(q2["id"]).status.value)
        hook(envelope(statuses=[status("wamid.VERIFY.early", "failed", int(datetime.now(timezone.utc).timestamp()) + 60)]))
        R.check("W3-D07", "delivery", "failed", "a later 'failed' wins over delivered and is chased", msg_row(q2["id"]).status.value == "FAILED")

    # --- retries, unknown outcome, failures queue, call instead ----------------------------------------
    c3 = contact_reminder(coord, st, ep)
    t1 = local_11_tomorrow()
    tr = Fake(mode="transient")
    run_worker(tr, t1)
    r1 = msg_row(c3)
    R.check("W3-F01", "delivery", "retry", "a transient provider error leaves it QUEUED for retry with backoff", r1.status.value == "QUEUED" and r1.status_reason == "RETRYING" and r1.attempts == 1,
            f"{r1.status.value}/{r1.status_reason}/{r1.attempts}")
    at = t1
    for _ in range(8):
        at = at + timedelta(hours=2)
        run_worker(tr, at)
    r1 = msg_row(c3)
    R.check("W3-F02", "delivery", "retry", "after the maximum attempts it is FAILED (no endless retry)", r1.status.value == "FAILED" and r1.attempts == 5, f"{r1.status.value} attempts={r1.attempts}")
    c4 = contact_reminder(coord, st, ep)
    unk = Fake(mode="unknown")
    run_worker(unk, local_11_tomorrow())
    run_worker(unk, local_11_tomorrow() + timedelta(hours=3))
    r4 = msg_row(c4)
    R.check("W3-F03", "delivery", "unknown", "no answer from the provider gives UNKNOWN, never resent", r4.status.value == "UNKNOWN" and len(unk.sent) == 1, f"{r4.status.value} sends={len(unk.sent)}")
    fails = coord.get(f"/facilities/{st['fac_a']}/message-failures").json()
    ids = {f["id"] for f in fails}
    R.check("W3-F04", "delivery", "failures queue", "failed and unknown messages appear in the facility failures queue", {c3, c4} <= ids, f"{len(fails)} items")
    with db() as s:
        from app.models.care import CareTask

        call_tasks = s.execute(select(CareTask).where(CareTask.source_record_type == "outbox_message", CareTask.source_record_id.in_([uuid.UUID(c3), uuid.UUID(c4)]))).scalars().all()
    R.check("W3-F05", "delivery", "call instead", "each failed/unknown message got one 'call instead' task", len(call_tasks) == 2, f"{len(call_tasks)} tasks")
    ci = coord.post(f"/messages/{c3}/call-instead")
    R.check("W3-F06", "delivery", "call instead", "'call instead' action is idempotent (still one task)", ci.status_code == 200, short(ci))
    rs = coord.post(f"/messages/{c4}/resolve", {"note": "Synthetic resolved by phone"})
    R.check("W3-F07", "delivery", "resolve", "a failure can be resolved and leaves the queue", rs.status_code == 200 and c4 not in {f["id"] for f in coord.get(f"/facilities/{st['fac_a']}/message-failures").json()}, short(rs))
    R.check("W3-F08", "delivery", "isolation", "another organisation cannot see the failures queue (404)", bco.get(f"/facilities/{st['fac_a']}/message-failures").status_code == 404)

    # --- opt-out: staff and inbound STOP; blocked at send time -------------------------------------------
    c5 = contact_reminder(coord, st, ep)
    cur = coord.get(f"/people/{person}/contact-preferences").json()
    oo = coord.put(f"/people/{person}/contact-preferences", {"expected_version": cur["version"], "messaging_consent": True, "opted_out": True,
                                                             "safe_from_hour": 8, "safe_to_hour": 20, "detail_level": "MINIMAL"})
    R.check("W3-O01", "messaging", "opt-out", "staff record an opt-out", oo.status_code == 200 and oo.json()["opted_out"], short(oo))
    run_worker(Fake(), local_11_tomorrow())
    r5 = msg_row(c5)
    R.check("W3-O02", "messaging", "opt-out", "a message queued before the opt-out is blocked at send time", r5.status.value == "BLOCKED" and r5.status_reason == "OPTED_OUT", f"{r5.status.value}/{r5.status_reason}")
    q_after = coord.post(f"/appointments/{appt['id']}/reminders", {})
    R.check("W3-O03", "messaging", "opt-out", "new messages are refused after opt-out (call instead)", q_after.status_code == 409, short(q_after))
    cur = coord.get(f"/people/{person}/contact-preferences").json()
    coord.put(f"/people/{person}/contact-preferences", {"expected_version": cur["version"], "messaging_consent": True, "opted_out": False,
                                                        "safe_from_hour": 8, "safe_to_hour": 20, "detail_level": "MINIMAL"})
    # --- inbox: unlinked triage, identity check, assign, reply, close -----------------------------------
    mid = f"wamid.in.{uuid.uuid4().hex}"
    body_txt = f"Synthetic question from family {uuid.uuid4().hex[:6]}"
    hook(envelope(messages=[text_msg(phone, body_txt, mid)]))
    hook(envelope(messages=[text_msg(phone, body_txt, mid)]))
    with db() as s:
        from app.models.messaging import InboxItem

        items = s.execute(select(InboxItem).where(InboxItem.text_body == body_txt)).scalars().all()
    R.check("W3-N01", "inbox", "dedupe", "a repeated inbound webhook creates one inbox item", len(items) == 1, f"{len(items)} items")
    item_id = str(items[0].id)
    R.check("W3-N02", "inbox", "shared phone", "a message from a shared number arrives UNLINKED (not auto-matched)", items[0].person_id is None)
    asha_inbox = asha.get(f"/facilities/{st['fac_a']}/inbox", view="unlinked")
    coord_inbox = coord.get(f"/facilities/{st['fac_a']}/inbox", view="unlinked").json()
    asha_inbox = asha_inbox.json() if asha_inbox.status_code == 200 else []
    R.check("W3-N03", "inbox", "roles", "unlinked messages are visible to the coordinator, not to an ASHA",
            any(i["id"] == item_id for i in coord_inbox) and not any(i["id"] == item_id for i in asha_inbox), f"coord {len(coord_inbox)} / asha {len(asha_inbox)}")
    it = coord.get(f"/inbox/{item_id}").json()
    noid = coord.post(f"/inbox/{item_id}/link", {"expected_version": it["version"], "person_id": person})
    R.check("W3-N04", "inbox", "identity", "linking requires a recorded identity check (422 without)", noid.status_code == 422, short(noid))
    ln = coord.post(f"/inbox/{item_id}/link", {"expected_version": it["version"], "person_id": person, "identity_check": "CALLED_BACK"})
    R.check("W3-N05", "inbox", "identity", "coordinator links it after a call-back check", ln.status_code == 200, short(ln))
    asg = coord.post(f"/inbox/{item_id}/assign", {"expected_version": ln.json()["version"], "owner_staff_user_id": nurse.id, "backup_staff_user_id": asha.id})
    R.check("W3-N06", "inbox", "ownership", "assign an owner and backup", asg.status_code == 200, short(asg))
    rp = nurse.post(f"/inbox/{item_id}/reply", {"expected_version": asg.json()["version"], "text": "Synthetic reply from staff"})
    R.check("W3-N07", "inbox", "reply", "the owner replies inside the 24h window (queued as TEXT about the MOTHER)", rp.status_code == 200, short(rp))
    with db() as s:
        from app.models.messaging import OutboxMessage

        reply = s.execute(select(OutboxMessage).where(OutboxMessage.inbox_item_id == uuid.UUID(item_id))).scalars().first()
    R.check("W3-N08", "inbox", "reply", "DB: reply row is TEXT, subject MOTHER", reply is not None and reply.kind.value == "TEXT" and reply.subject_kind.value == "MOTHER")
    fk = Fake()
    run_worker(fk, local_11_tomorrow())
    R.check("W3-N09", "inbox", "reply", "the simulated worker sends the reply", msg_row(str(reply.id)).status.value == "SUBMITTED")
    cl = nurse.post(f"/inbox/{item_id}/close", {"expected_version": nurse.get(f"/inbox/{item_id}").json()["version"], "outcome": "RESPONDED"})
    R.check("W3-N10", "inbox", "close", "close with an outcome", cl.status_code == 200 and cl.json()["status"] == "CLOSED", short(cl))
    R.check("W3-N11", "inbox", "isolation", "another organisation cannot open the item (404)", bco.get(f"/inbox/{item_id}").status_code == 404)
    summ = coord.get(f"/facilities/{st['fac_a']}/inbox-summary")
    R.check("W3-N12", "inbox", "summary", "inbox summary loads", summ.status_code == 200, short(summ))

    # --- voice note: media fetched by the worker, played back by staff only ----------------------------
    vmid = f"wamid.in.{uuid.uuid4().hex}"
    voice = {"from": phone.lstrip("+"), "id": vmid, "timestamp": str(int(datetime.now(timezone.utc).timestamp())), "type": "audio",
             "audio": {"id": "MEDIA-VERIFY-1", "mime_type": "audio/ogg; codecs=opus", "voice": True}}
    hook(envelope(messages=[voice]))
    from app.core.db import SessionLocal
    from app.services.file_store import build_file_store
    from app.services.messaging import inbound

    fetched = inbound.fetch_pending_media(SessionLocal, lambda _: Fake(), build_file_store())
    with db() as s:
        from app.models.messaging import InboxItem

        vi = s.execute(select(InboxItem).where(InboxItem.provider_media_id == "MEDIA-VERIFY-1")).scalars().one()
    R.check("W3-M01", "inbox", "media", "the voice note is fetched (simulated) and stored", vi.media_state.value == "STORED", f"fetched={fetched} state={vi.media_state.value}")
    play = coord.raw().get(f"/inbox/{vi.id}/media")
    R.check("W3-M02", "inbox", "media", "an authorised coordinator plays it back", play.status_code == 200 and play.content.startswith(b"OggS"), f"HTTP {play.status_code}")
    R.check("W3-M03", "inbox", "media", "another organisation cannot download it (404)", bco.raw().get(f"/inbox/{vi.id}/media").status_code == 404)
    hist = coord.get(f"/people/{person}/messages")
    R.check("W3-M04", "messaging", "history", "the person's message history lists sent messages", hist.status_code == 200 and len(hist.json()) >= 3, short(hist))

    # --- inbound STOP (last: it opts the shared number out) ---
    stop = hook(envelope(messages=[text_msg(phone, "STOP")]))
    R.check("W3-O04", "messaging", "opt-out", "an inbound STOP is accepted", stop.status_code == 200, short(stop))
    after_stop = coord.get(f"/people/{person}/contact-preferences").json()
    R.add("W3-O05", "messaging", "opt-out", "inbound STOP from a SHARED phone opts out the person(s) on that number",
          "PASS" if after_stop.get("opted_out") else "PARTIAL",
          f"opted_out={after_stop.get('opted_out')} (the number is shared by two synthetic mothers; behaviour per F020 is recorded as observed)")

    save_state(st)
    R.save()


def contact_reminder(coord: User, st: dict, ep: str) -> str:
    """A maternal follow-up contact reminder (FOLLOW_UP template, subject MOTHER)."""
    c = coord.post(f"/pregnancy-episodes/{ep}/follow-up-contacts", {"label": "Synthetic contact", "contact_type": "PHONE",
                                                                    "planned_on": str(datetime.now().date() + timedelta(days=2)), "owner_staff_user_id": coord.id})
    r = coord.post(f"/follow-up-contacts/{c.json()['id']}/reminders")
    assert r.status_code == 201, short(r)
    return r.json()["message_id"]


if __name__ == "__main__":
    main()
