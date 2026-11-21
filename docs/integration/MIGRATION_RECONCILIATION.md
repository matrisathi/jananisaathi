# Migration reconciliation

## Situation
| Branch | New revisions (parent → child) | Tables / objects |
|---|---|---|
| Registration (D16) | `d2b6e8f0a1c3` → `e4c1a7b9d2f6` | 14 new tables; new columns on `person`, `pregnancy_episode`, `episode_dating`, `contact_method`; new enums and check constraints |
| Security | `d2b6e8f0a1c3` → `f3a8c2d1e7b4` → `a6e9d4b2c8f1` | `audit_event.organization_id` / `facility_id` + index; new `pending_delivery_status` |

- **Conflicting heads:** yes, two heads from the same parent.
- **Incompatible schema assumptions:** none found. The object sets are disjoint. Neither branch reads the other's tables. The exact-grants test lists both branches' tables.
- **Historical edits:** the security branch changed only `downgrade()` bodies of `0001`, `0002` and `79d282bcc5f3` (see `docs/security/remediation-week1-week3/DATABASE_ROLLBACK_FIX.md`).

## Strategy (approved by the user on 21 Nov 2026)
**An Alembic merge revision**, `b7c3e9d1f2a4_merge_registration_and_security.py`:
- `down_revision = ("e4c1a7b9d2f6", "a6e9d4b2c8f1")`
- empty `upgrade()` and `downgrade()`.

**Rejected alternative:** re-pointing `f3a8c2d1e7b4` onto `e4c1a7b9d2f6`. It edits an existing migration, and it is unsafe if any database already applied either branch at its original position, which cannot be checked here.

**Not done:** no existing migration renamed, re-pointed or rewritten; no destructive database command; no shared database touched.

## Verification
Run on a **disposable PostgreSQL 16 cluster** (`localhost:5434`, data directory in the session scratch folder). Every alembic command went through the new DB-target guard in `alembic/env.py`. Script: `mig_reconcile.sh` (session scratch).

| # | Scenario | Result |
|---|---|---|
| A | Fresh database → `head` | `b7c3e9d1f2a4`; 50 tables, 56 enums, app role present, no default ACL for the app role. Schema fingerprint recorded |
| B | Database at registration head `e4c1a7b9d2f6` (49 tables) → `head` | Same fingerprint as A |
| C | Database at security head `a6e9d4b2c8f1` (36 tables) → `head` | Same fingerprint as A |
| D | `head` → branch point `d2b6e8f0a1c3` → `head` | Both branches' objects removed (`lab_test`, `pending_delivery_status`, `audit_event.organization_id` gone; 35 tables); re-applied to the same fingerprint as A |
| E | `head` → `base` → `head` (after dropping B/C's databases: the app role is cluster-wide) | Base: only `alembic_version`, 0 enums, app role dropped, 0 default ACLs. Re-applied to the same fingerprint as A |
| F | `alembic heads` | Exactly one: `b7c3e9d1f2a4` |

**The fingerprint is an md5 of:**
- every `public` column (table, column, type, nullability)
- every enum with its labels in order
- every app-role table grant.

In-suite: `tests/test_migration_rollback.py` runs in the full backend suite (`TEST_REPORT.md`).

## Limitations
- Not run against a hosted (Supabase-like) role layout, nor with data present in every table.
- **Do not run any of this against the shared team database.** Before deploying anywhere, someone with access must record which revision each existing database is at. The merge revision handles both branch heads, but a database at an unknown older revision should be checked first.
