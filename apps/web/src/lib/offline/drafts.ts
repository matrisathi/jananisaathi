/**
 * Offline field visit drafts (W5-B2; F033, T016, AT20).
 * Design: docs/development/week4-week5/OFFLINE_SYNC_DESIGN.md.
 *
 * - Only drafts and a minimal caseload list (contact id, label, subject name,
 *   planned date, version) are kept on the device: never a medical record.
 * - Every draft gets a stable operation ID when it is created. The server
 *   applies it once, so retries and repeated syncs can never duplicate a visit.
 * - A draft is frozen after its first send attempt: editing it then could
 *   change what an operation ID means.
 * - Drafts belong to one signed-in user. They are deleted on sign-out (after
 *   a warning if any are unsent) and are never shown to another user.
 */
import type { SyncResult, VisitDraftBody } from "../../api/childCare";

export type DraftState = "pending" | "sending" | "failed" | "synced" | "conflict" | "rejected";

export interface CaseloadItem {
  contact_id: string;
  label: string;
  subject_name: string;
  subject: "MOTHER" | "CHILD";
  planned_on: string;
  version: number;
}

export interface VisitDraft {
  operation_id: string;
  owner_staff_id: string;
  contact: CaseloadItem;
  completed_on: string;
  completion_source: VisitDraftBody["completion_source"];
  outcome_note: string;
  measurements: VisitDraftBody["measurements"];
  created_at: string;
  updated_at: string;
  state: DraftState;
  attempts: number;
  last_error: string | null;
  conflict_id: string | null;
}

/** Storage behind the drafts: IndexedDB in the browser, memory in tests. */
export interface DraftStore {
  listDrafts(owner: string): Promise<VisitDraft[]>;
  putDraft(draft: VisitDraft): Promise<void>;
  /** Writes only if the draft is still stored (a sign-out may have deleted it meanwhile). */
  updateDraft(draft: VisitDraft): Promise<void>;
  deleteDraft(operationId: string): Promise<void>;
  getCaseload(owner: string): Promise<CaseloadItem[] | null>;
  putCaseload(owner: string, items: CaseloadItem[]): Promise<void>;
  clearOwner(owner: string): Promise<void>;
}

export class MemoryDraftStore implements DraftStore {
  drafts = new Map<string, VisitDraft>();
  caseloads = new Map<string, CaseloadItem[]>();
  async listDrafts(owner: string) {
    return [...this.drafts.values()].filter((d) => d.owner_staff_id === owner).map((d) => ({ ...d }));
  }
  async putDraft(draft: VisitDraft) {
    this.drafts.set(draft.operation_id, { ...draft });
  }
  async updateDraft(draft: VisitDraft) {
    if (this.drafts.has(draft.operation_id)) this.drafts.set(draft.operation_id, { ...draft });
  }
  async deleteDraft(operationId: string) {
    this.drafts.delete(operationId);
  }
  async getCaseload(owner: string) {
    return this.caseloads.get(owner) ?? null;
  }
  async putCaseload(owner: string, items: CaseloadItem[]) {
    this.caseloads.set(owner, items);
  }
  async clearOwner(owner: string) {
    for (const [k, d] of this.drafts) if (d.owner_staff_id === owner) this.drafts.delete(k);
    this.caseloads.delete(owner);
  }
}

const DB_NAME = "matrisathi-field";
const DRAFTS = "drafts";
const CASELOAD = "caseload";

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(DRAFTS)) db.createObjectStore(DRAFTS, { keyPath: "operation_id" }).createIndex("owner", "owner_staff_id");
      if (!db.objectStoreNames.contains(CASELOAD)) db.createObjectStore(CASELOAD, { keyPath: "owner" });
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function tx<T>(store: string, mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T> | void): Promise<T | undefined> {
  return openDb().then(
    (db) =>
      new Promise((resolve, reject) => {
        const t = db.transaction(store, mode);
        const req = fn(t.objectStore(store));
        t.oncomplete = () => {
          db.close();
          resolve(req ? (req.result as T) : undefined);
        };
        t.onerror = () => reject(t.error);
      }),
  );
}

export class IndexedDbDraftStore implements DraftStore {
  async listDrafts(owner: string) {
    const all = (await tx<VisitDraft[]>(DRAFTS, "readonly", (s) => s.index("owner").getAll(owner))) ?? [];
    return all;
  }
  async putDraft(draft: VisitDraft) {
    await tx(DRAFTS, "readwrite", (s) => s.put(draft));
  }
  async updateDraft(draft: VisitDraft) {
    // One transaction: check and write cannot interleave with clearOwner.
    await tx(DRAFTS, "readwrite", (s) => {
      const req = s.getKey(draft.operation_id);
      req.onsuccess = () => {
        if (req.result !== undefined) s.put(draft);
      };
    });
  }
  async deleteDraft(operationId: string) {
    await tx(DRAFTS, "readwrite", (s) => s.delete(operationId));
  }
  async getCaseload(owner: string) {
    const row = await tx<{ owner: string; items: CaseloadItem[] } | undefined>(CASELOAD, "readonly", (s) => s.get(owner));
    return row?.items ?? null;
  }
  async putCaseload(owner: string, items: CaseloadItem[]) {
    await tx(CASELOAD, "readwrite", (s) => s.put({ owner, items }));
  }
  async clearOwner(owner: string) {
    const mine = await this.listDrafts(owner);
    for (const d of mine) await this.deleteDraft(d.operation_id);
    await tx(CASELOAD, "readwrite", (s) => s.delete(owner));
  }
}

let defaultStore: DraftStore | null = null;
export function draftStore(): DraftStore {
  if (!defaultStore) defaultStore = typeof indexedDB !== "undefined" ? new IndexedDbDraftStore() : new MemoryDraftStore();
  return defaultStore;
}

export function newOperationId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `00000000-0000-4000-8000-${Date.now().toString(16).padStart(12, "0").slice(-12)}`;
}

export function newDraft(owner: string, contact: CaseloadItem, fields: Pick<VisitDraft, "completed_on" | "completion_source" | "outcome_note" | "measurements">, now = new Date()): VisitDraft {
  const iso = now.toISOString();
  return { operation_id: newOperationId(), owner_staff_id: owner, contact, ...fields, created_at: iso, updated_at: iso, state: "pending", attempts: 0, last_error: null, conflict_id: null };
}

/** Editable only while it has never been sent. */
export function canEdit(d: VisitDraft): boolean {
  return d.state === "pending" && d.attempts === 0;
}

/** Unsent work that would be lost by signing out. */
export function unsent(drafts: VisitDraft[]): VisitDraft[] {
  return drafts.filter((d) => d.state === "pending" || d.state === "failed" || d.state === "sending");
}

export function toBody(d: VisitDraft): VisitDraftBody {
  return {
    operation_id: d.operation_id,
    contact_id: d.contact.contact_id,
    base_version: d.contact.version,
    completed_on: d.completed_on,
    completion_source: d.completion_source,
    outcome_note: d.outcome_note || null,
    measurements: d.contact.subject === "CHILD" ? d.measurements : [],
    drafted_at: d.created_at,
  };
}

/** Sends one draft and records the honest outcome. A network failure leaves
 * it "failed" for a retry with the same operation ID. */
export async function syncOne(store: DraftStore, draft: VisitDraft, send: (b: VisitDraftBody) => Promise<SyncResult>): Promise<VisitDraft> {
  const next: VisitDraft = { ...draft, attempts: draft.attempts + 1, state: "sending", updated_at: new Date().toISOString() };
  await store.updateDraft(next);
  try {
    const r = await send(toBody(draft));
    next.state = r.result === "APPLIED" ? "synced" : r.result === "CONFLICT" ? "conflict" : "rejected";
    next.last_error = r.result === "APPLIED" ? null : r.reason;
    next.conflict_id = r.conflict_id;
  } catch (err) {
    next.state = "failed";
    next.last_error = err instanceof Error ? err.message : "Could not reach the server";
  }
  next.updated_at = new Date().toISOString();
  await store.updateDraft(next); // never resurrect a draft deleted at sign-out (D-06)
  return next;
}

/** Sends every pending or failed draft of this user, one at a time. */
export async function syncAll(store: DraftStore, owner: string, send: (b: VisitDraftBody) => Promise<SyncResult>): Promise<VisitDraft[]> {
  const out: VisitDraft[] = [];
  for (const d of await store.listDrafts(owner)) {
    out.push(d.state === "pending" || d.state === "failed" ? await syncOne(store, d, send) : d);
  }
  return out;
}
