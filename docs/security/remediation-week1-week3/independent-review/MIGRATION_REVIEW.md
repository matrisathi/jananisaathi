# Migration review (static; nothing executed)

**Scope:**
- Edits to the `downgrade()` functions of `0001_initial_schema`, `0002_app_role_grants` and `79d282bcc5f3`
- New revisions `f3a8c2d1e7b4` and `a6e9d4b2c8f1`

**Method:** reading the code plus `git diff -U0`. No migration was run and no database was contacted in this review. The apply → rollback → re-apply results quoted from the remediation are **not re-verified here**: running them would mean running migrations, which this review's rules forbid.

## 1. Chain consistency
The `revision` / `down_revision` pairs read from all 16 files form a single linear chain:

```
c000bd49c621 → 0002_app_role_grants → 79d282bcc5f3 → 67ca239c7fe7 → a13d5e0c7f01 → b2f8c41d9e02
→ b9d0e2a7c3f1 → c3a91f7b2d04 → d5e7a2b9c104 → e6f1b3c8d205 → f7a2c4d9e306 → a8b3d5e1f407
→ c9e4f1a2b3d5 → d2b6e8f0a1c3 → f3a8c2d1e7b4 (new) → a6e9d4b2c8f1 (new, head)
```

Single head. The two new revisions are appended after the previous head. **Verified.**

## 2. Edits to historical migrations
| File | `downgrade()` starts at line | Diff hunk starts at line (new file) | Lines removed | Upgrade touched? |
|---|---|---|---|---|
| `0001_initial_schema.py` | 145 | 160 | 0 | No |
| `0002_app_role_grants.py` | 89 | 93 | 0 | No |
| `79d282bcc5f3_…py` | 90 | 91 | 0 | No |

All three edits are **pure additions inside `downgrade()`**. Revision ids, `down_revision` and `upgrade()` bodies are byte-identical to `2610823`. Alembic stores only the revision id in `alembic_version` and has no checksums, so a database that already applied these revisions is unaffected until someone **downgrades through** them. **Verified.**

### 2.1 `79d282bcc5f3.downgrade`: revoke the default privilege
- **Correctness.** It is the exact inverse of the `ALTER DEFAULT PRIVILEGES … GRANT … TO matrisathi_app` in the same file's `upgrade()`, with the same `current_user` targeting. `b9d0e2a7c3f1.downgrade` re-grants the default privilege, so reaching 79d282's downgrade with the privilege in place is the expected state, and revoking it is correct.
- **Destructive?** No. It removes one default ACL entry; no data or object is affected.
- **Limitation.** `FOR ROLE current_user`: if the role running the downgrade differs from the role that ran the upgrade (for example a different migrator account on a hosted database), the revoke targets the wrong role. It then quietly does nothing, and the original failure would reappear at 0002. Not covered by any test.

### 2.2 `0002_app_role_grants.downgrade`: clear the app role's default privileges before `DROP ROLE`
- **Correctness.** It runs only if the role exists. It revokes default privileges on TABLES and SEQUENCES that `current_user` holds for `matrisathi_app` in `public`. This is narrowly scoped: no `DROP OWNED`, no `CASCADE`, no other roles or schemas.
- **Destructive?** `DROP ROLE matrisathi_app` was already in the original downgrade. Dropping a **cluster-wide** login role is inherently cross-database. PostgreSQL refuses if the role still holds privileges in any other database on the cluster, so it cannot silently break another database. This safety property is a PostgreSQL behaviour, not something the remediation added.
- **Risk.** If run against a shared cluster where other environments use `matrisathi_app`, the downgrade correctly fails. Operators must understand that "downgrade to base" on a shared cluster is not expected to succeed.

### 2.3 `0001_initial_schema.downgrade`: drop five enum types
- The five types (`pregnancy_episode_status`, `dating_source`, `contact_type`, `staff_role`, `audit_outcome`) are created **only** by `0001` (grep across all revisions). `c9e4f1a2b3d5` renames and re-creates `staff_role` within its own downgrade and leaves a type of the same name behind, which 0001 then drops.
- The drop is `DROP TYPE IF EXISTS <name>` **without CASCADE**, after every table that used the types has been dropped. If any column still used a type, PostgreSQL would refuse rather than cascade. **Not destructive beyond the rollback's intent.**
- `IF EXISTS` hides the case where a type was already missing. That is acceptable for a rollback.

### 2.4 New revisions
| Revision | Upgrade | Downgrade | Notes |
|---|---|---|---|
| `f3a8c2d1e7b4` | Two nullable UUID columns on `audit_event`; `CREATE INDEX ix_audit_event_org_occurred` | Drop index, then columns | `ADD COLUMN` with no default is metadata-only in PG 11+. **`CREATE INDEX` is not `CONCURRENTLY`**: on a large `audit_event` table it blocks audit **inserts** while it builds, and every audited request writes one. Low risk now (no production), but plan it before any large-volume deployment. No FK, by design. |
| `a6e9d4b2c8f1` | New `pending_delivery_status` table: FK to `messaging_channel`, unique `(channel_id, provider_message_id, status)`, CHECK on status, index on `received_at`, app grant RW | Drop index, then table | The downgrade **drops held callbacks**. They are transient (7-day TTL), but a rollback while callbacks are held loses them. Acceptable; should be documented in the release notes. |

## 3. Answers to the review questions
| # | Question | Assessment |
|---|---|---|
| 1 | Do the rollback steps correctly reverse the intended changes? | Yes, for all three edits (see 2.1–2.3), subject to the `current_user` limitation. |
| 2 | Are they destructive? | No more than the original rollback design. The only drops are named enum types (no CASCADE) and the pre-existing `DROP ROLE`. |
| 3 | Compatible with databases that already applied them? | Yes. Upgrade paths and ids are unchanged; there are no checksums. |
| 4 | Are enum types removed safely? | Yes: after their tables, no CASCADE, by name. |
| 5 | Are permissions revoked appropriately? | Yes, scoped to `matrisathi_app` and `current_user` in `public`. |
| 6 | Is the chain consistent? | Yes, one head (§1). |
| 7 | Are dependencies ordered correctly? | Yes. 79d282's revoke runs after b9d0's re-grant during descent. 0002's cleanup runs before `DROP ROLE`. 0001 drops tables before types. |
| 8 | Could a rollback remove objects that something else relies on? | Only the cluster-wide role, which PostgreSQL protects (2.2). The enum drops affect only types created by 0001. |
| 9 | Is a fresh apply → rollback → re-apply test sufficient? | **No.** It proves the empty-database path only. |
| 10 | What extra verification is needed? | See §4. |
| 11 | Do the history changes need special review? | **Yes.** Editing applied migrations is a team-policy question. |

## 4. Verification still required before acceptance
1. Rollback **with data present**: synthetic rows in every table, including ANM memberships, where `c9e4f1a2b3d5.downgrade` refuses by design.
2. Rollback where the downgrading role differs from the upgrading role, and on a Supabase-like role layout (`postgres` as `current_user`, platform roles holding default privileges). Use a disposable hosted copy, **never the shared team DB**.
3. A single-step `downgrade -1` / `upgrade +1` for every revision, not only base and the last two.
4. After D16 is re-parented (see `INTEGRATION_RISK_REVIEW.md`), the full cycle again across the combined chain.
5. Timing of the `f3a8c2d1e7b4` index build on a realistically sized `audit_event` copy.
6. A tech-lead decision on whether editing historical `downgrade()` bodies is acceptable, or whether the team prefers a documented "no downgrade below revision X" policy.

## 5. In-suite regression test (`tests/test_migration_rollback.py`)
- It refuses non-localhost hosts.
- It creates and drops its own database.
- It checks the default-ACL state at 79d282, at head and at 0002, and re-applies.
- It stops at 0002 by design (the cluster-wide role), so it **does not cover** the enum fix in 0001.
- It **runs migrations**, so it was not executed in this review.

**Classification: Verified with limitations.** The code changes are correct and minimal on static review. Execution evidence comes only from the remediation author's isolated run and was not independently reproduced, and several real-world rollback scenarios (§4) are untested.
