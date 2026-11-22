import { describe, expect, it } from "vitest";
import type { SyncResult, VisitDraftBody } from "../../api/childCare";
import { canEdit, MemoryDraftStore, newDraft, syncAll, syncOne, toBody, unsent, type CaseloadItem } from "./drafts";

const contact: CaseloadItem = { contact_id: "c1", label: "Synthetic visit", subject_name: "Synthetic Baby", subject: "CHILD", planned_on: "2026-11-21", version: 3 };
const fields = { completed_on: "2026-11-21", completion_source: "IN_PERSON" as const, outcome_note: "Synthetic note", measurements: [{ kind: "WEIGHT" as const, value: "3.9", unit: "kg" }] };

/** A fake server that applies an operation ID once (like the real one). */
function server() {
  const applied = new Map<string, SyncResult>();
  const calls: VisitDraftBody[] = [];
  let offline = false;
  return {
    calls,
    applied,
    setOffline: (v: boolean) => (offline = v),
    send: async (b: VisitDraftBody): Promise<SyncResult> => {
      calls.push(b);
      if (offline) throw new TypeError("Failed to fetch");
      const prev = applied.get(b.operation_id);
      if (prev) return { ...prev, replayed: true };
      const r: SyncResult = { operation_id: b.operation_id, result: "APPLIED", reason: null, contact_id: b.contact_id, contact_version: 4, conflict_id: null, replayed: false };
      applied.set(b.operation_id, r);
      return r;
    },
  };
}

describe("offline visit drafts (AT20)", () => {
  it("keeps a stable operation ID and the contact's base version", () => {
    const d = newDraft("staff-1", contact, fields);
    expect(d.operation_id).toMatch(/[0-9a-f-]{36}/);
    expect(toBody(d)).toMatchObject({ operation_id: d.operation_id, contact_id: "c1", base_version: 3 });
  });

  it("offline, then reconnect twice: one server record", async () => {
    const store = new MemoryDraftStore();
    const api = server();
    const d = newDraft("staff-1", contact, fields);
    await store.putDraft(d);
    api.setOffline(true);
    const failed = await syncOne(store, d, api.send);
    expect(failed.state).toBe("failed");
    expect(unsent(await store.listDrafts("staff-1"))).toHaveLength(1);
    api.setOffline(false);
    await syncAll(store, "staff-1", api.send);
    await syncAll(store, "staff-1", api.send); // synced drafts are not sent again
    const [after] = await store.listDrafts("staff-1");
    expect(after.state).toBe("synced");
    expect(api.applied.size).toBe(1);
    expect(new Set(api.calls.map((c) => c.operation_id))).toEqual(new Set([d.operation_id]));
  });

  it("a retry after a lost response reuses the same operation ID", async () => {
    const store = new MemoryDraftStore();
    const api = server();
    const d = newDraft("staff-1", contact, fields);
    await store.putDraft(d);
    // The server applied it, but the answer never reached the phone.
    await api.send(toBody(d));
    const r = await syncOne(store, { ...d, state: "failed", attempts: 1 }, api.send);
    expect(r.state).toBe("synced");
    expect(api.applied.size).toBe(1);
  });

  it("shows conflicts and rejections honestly", async () => {
    const store = new MemoryDraftStore();
    const d = newDraft("staff-1", contact, fields);
    const conflict = await syncOne(store, d, async (b) => ({ operation_id: b.operation_id, result: "CONFLICT", reason: "RECORD_CHANGED", contact_id: "c1", contact_version: 5, conflict_id: "x1", replayed: false }));
    expect(conflict).toMatchObject({ state: "conflict", last_error: "RECORD_CHANGED", conflict_id: "x1" });
    const rejected = await syncOne(store, newDraft("staff-1", contact, fields), async (b) => ({ operation_id: b.operation_id, result: "REJECTED", reason: "NOT_ASSIGNED", contact_id: "c1", contact_version: null, conflict_id: null, replayed: false }));
    expect(rejected.state).toBe("rejected");
  });

  it("drafts are frozen after the first send attempt", async () => {
    const d = newDraft("staff-1", contact, fields);
    expect(canEdit(d)).toBe(true);
    expect(canEdit({ ...d, attempts: 1, state: "failed" })).toBe(false);
  });

  it("belong to one user and are cleared on sign-out", async () => {
    const store = new MemoryDraftStore();
    await store.putDraft(newDraft("staff-1", contact, fields));
    await store.putDraft(newDraft("staff-2", contact, fields));
    await store.putCaseload("staff-1", [contact]);
    expect(await store.listDrafts("staff-2")).toHaveLength(1);
    await store.clearOwner("staff-1");
    expect(await store.listDrafts("staff-1")).toEqual([]);
    expect(await store.getCaseload("staff-1")).toBeNull();
    expect(await store.listDrafts("staff-2")).toHaveLength(1);
  });

  it("never sends measurements for a mother's visit", () => {
    const d = newDraft("staff-1", { ...contact, subject: "MOTHER" }, fields);
    expect(toBody(d).measurements).toEqual([]);
  });

  it("a sync still in flight at sign-out does not write the draft back (D-06)", async () => {
    const store = new MemoryDraftStore();
    const api = server();
    const d = newDraft("staff-1", contact, fields);
    await store.putDraft(d);
    let release: () => void = () => undefined;
    const gate = new Promise<void>((r) => (release = r));
    const slowSend = async (b: VisitDraftBody) => {
      await gate;
      return api.send(b);
    };
    const inFlight = syncOne(store, d, slowSend);
    await new Promise((r) => setTimeout(r, 0));
    await store.clearOwner("staff-1"); // sign-out while the request is out
    release();
    await inFlight;
    expect(await store.listDrafts("staff-1")).toEqual([]);
  });
});
