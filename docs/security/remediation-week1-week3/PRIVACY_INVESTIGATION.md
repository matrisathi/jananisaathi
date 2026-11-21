# PRIVACY-01: possibly non-synthetic uploaded media (audit P0-6)

**Status: NEEDS OWNER ACTION.** It is not confirmed whether the file is synthetic. Treat it as potentially real personal data until the owner decides.

## What was and was not done
- The file was **not opened, rendered, hashed, copied, moved, uploaded or deleted**. Its stored name and path, and the original filename recorded in the logs, are **not reproduced** in this report.
- No AI or external service received the file or its metadata.
- Only the following metadata was collected: counts, git status, date, size, storage configuration key names. All checks were on this machine. The shared database was **not** queried.

## Findings (redacted)
| Question | Finding |
|---|---|
| Location | One file in the API's **local development file store**, under the main working tree's `apps/api/.data/files/` in a two-level content-addressed subdirectory. It is not in the remediation worktree, and no other `.data` directory exists in the workspace. |
| File type | It is stored without an extension (by content hash), so its type is not known from the name. The content was not inspected to find out. |
| Size / date | About 84 KB. Last modified 14 Nov 2026. The upload request in the API access log is dated 10 Nov 2026. The mismatch is not explained; the owner should check. |
| Tracked in Git? | **No.** The path is gitignored (`.gitignore` line 22). It is not in the index, not in any commit on any ref (`git log --all`), and not in the stash. |
| Test fixture / seed data? | **No.** No test, fixture or seed script references it. Tests use synthetic bytes in temporary directories. |
| Uploaded to shared storage? | **Unlikely for the bytes.** The developer's `.env` has no `FILE_STORE_BACKEND` key, so the default `local` store applied: bytes go to local disk only, not to the Supabase storage bucket. |
| Metadata in a shared database? | **Possible. Owner to check.** The upload went through `POST /api/v1/files`, which writes a `file_object` row (original filename, subject person id, uploader). Local `.env` backups suggest the developer switched `apps/api/.env` to the **shared, US-hosted team database** on about 8 Nov (file names `api.env.backup-before-supabase*`). If so, that metadata row is in the shared database (region question D09). Not verified: querying the shared database is out of scope and was not done. |
| Other copies | The original filename appears in the developer's local **access logs** (`_localdev/api.out.log`: 1 upload line; 2 lines reference a WhatsApp-style name). Uvicorn logs query strings (audit P2-12), so the logs are a second copy of the metadata. |
| Copied to other environments? | No staging exists (audit P0-3), so not that way. Not determinable for personal backups or sync tools; the owner should check. |

## Required owner / privacy actions (do not automate)
1. **Stop using the artifact.** Do not open it in shared sessions, screenshots, demos or AI tools. Do not move or duplicate it.
2. **Project owner / privacy contact:** ask the developer (who uploaded it on about 10 Nov) whether it is synthetic.
   - If it is **synthetic**: record that confirmation, then delete it and the matching log lines in the normal way.
   - If it is **real or unknown**: follow the organisation's incident / privacy procedure (records of processing, notification assessment). Then delete according to that procedure.
3. **Shared database:** an authorised owner checks the `file_object` table in the shared team database for a row matching this upload, and handles it under the same decision. Confirm whether the shared DB holds only synthetic data (audit P0-5) and whether its region is acceptable (D09).
4. **Logs:** treat `_localdev/*.log` as containing personal metadata. Handle them with the file (retain or delete per procedure). Separately, stop logging query strings (P2-12; not in this remediation's scope).
5. **No Git history rewrite is needed.** The file was never committed.

## Relation to the other fixes
SECURITY-03 now refuses `ENV=development` against a non-local database. That is the configuration under which this upload's metadata could have reached the shared database. The developer must move local development to a local database (see `SECURITY_FIX_DETAILS.md`).
