# PlacementPilot AI demo run sheet

Machine-specific run sheet prepared for the verified demo checkout:

- Repository: `C:\Users\sumer\OneDrive\Desktop\Ibrahim Projects\PlacementPilotAi\PlacementPilot-AI`
- Branch/SHA: `main` / `f8fc1413696ff4304848754cfff7201ac66c6ef2`
- Backend: `http://127.0.0.1:8010`
- React app: `http://127.0.0.1:18740`
- Database: `C:\Users\sumer\AppData\Local\Temp\placementpilot-demo-13671bceb33f4c6b914196ca14d5cfeb.db`
- Task 7 backup: `C:\Users\sumer\AppData\Local\Temp\placementpilot-demo-13671bceb33f4c6b914196ca14d5cfeb-known-good-with-students.db`
- Current Task 8 checkpoint backup: `C:\Users\sumer\AppData\Local\Temp\placementpilot-demo-13671bceb33f4c6b914196ca14d5cfeb-task8-known-good.db`

The database and backups are temporary files on this machine, not repository
files. Do not delete them until the demonstration is finished. This run sheet
contains no passwords or provider credentials. Keep the synthetic account
credentials private; do not reuse them for real services.

## Current verified state

- The backend is configured for the disposable SQLite database, bound to
  `127.0.0.1`, with catalog writes and Groq disabled.
- `GET http://127.0.0.1:8010/health` returned `{"status":"ok"}`.
- `http://127.0.0.1:18740/` returned HTTP 200.
- The database contains 72 MCQs, 6 topics, 12 learning links and 14 coding
  problems.
- Student A has no assessment history. Student B has five completed assessments
  and 20 saved answers: two Loops benchmarks, two MCQ path practices (Arrays
  and Functions), and one Stacks benchmark.
- The live database, Task 7 backup and Task 8 checkpoint passed SQLite integrity
  checks. A restore drill on a separate throwaway copy removed a temporary
  change and matched the backup's table counts. The live demo database was not
  reset.
- A controlled backend outage returned a recoverable dashboard 502 with a
  refresh action. After restart, the fresh JWT secret invalidated the old
  session as expected; signing in again restored Student B's saved dashboard.
- The React app uses Vite's same-origin `/api` proxy. A direct cross-origin
  browser request is not the documented setup and does not replace that proxy.

## Live rehearsal state after Task 8 checks

Student B's path shows the two completed path activities. The Tutor fallback
was also exercised: one empty conversation exists and no messages were saved.
The Stacks benchmark was used for a double-submit check. Student A remains clean.
The Task 8 checkpoint has the same student, attempt, answer and path-practice
counts as the live database.

The known-good backup above is intentionally the earlier Task 7 snapshot: it
contains both students and only Student B's two Loops benchmarks. Restoring it
will remove the later Task 8 practice activity and empty Tutor conversation.
The separate Task 8 checkpoint backup includes the current browser-check state.
Preserve the live database or Task 8 checkpoint if you want to keep all five
completed assessments.

## Use the running demo

Open `http://127.0.0.1:18740/` and sign in to a synthetic account. Student A is
the clean account; Student B has genuine completed assessment history. For
account-isolation checks, use separate browser tabs and sign out before
switching accounts. Reloading may require signing in again because sessions
are held in tab memory.

The current frontend and backend processes are already running in their own
terminals. Do not start a second server on either port. Keep both terminals
open while rehearsing. To stop only these servers, focus each corresponding
terminal and press Ctrl+C.

## Restart the backend

If the backend process has stopped, open a new PowerShell terminal at the
repository root. Confirm the database exists before starting; do not substitute
the root application database or another existing rehearsal database.

```powershell
Set-Location 'C:\Users\sumer\OneDrive\Desktop\Ibrahim Projects\PlacementPilotAi\PlacementPilot-AI'
$demoDb = 'C:\Users\sumer\AppData\Local\Temp\placementpilot-demo-13671bceb33f4c6b914196ca14d5cfeb.db'
if (!(Test-Path -LiteralPath $demoDb)) { throw 'Demo database is missing; stop and inspect before proceeding.' }
$env:DATABASE_URL = 'sqlite:///' + $demoDb.Replace('\', '/')
$env:JWT_SECRET_KEY = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
$env:ACCESS_TOKEN_EXPIRE_MINUTES = '30'
$env:JWT_ALGORITHM = 'HS256'
$env:CATALOG_ADMIN_API_KEY = ''
$env:GROQ_API_KEY = ''
$env:GROQ_MODEL = ''
$env:DEBUG = 'false'
.\.venv\Scripts\python.exe -c "import os,uvicorn; os.environ.update(GROQ_API_KEY='',GROQ_MODEL='',CATALOG_ADMIN_API_KEY='',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1'); uvicorn.run('backend.app.main:app',host='127.0.0.1',port=8010)"
```

The generated JWT secret is terminal-local. Restarting with a fresh secret
invalidates earlier sessions but does not remove saved assessment data.

## Restart the React app

Use another PowerShell terminal at the repository root:

```powershell
Set-Location 'C:\Users\sumer\OneDrive\Desktop\Ibrahim Projects\PlacementPilotAi\PlacementPilot-AI'
$env:API_PROXY_TARGET = 'http://127.0.0.1:8010'
npm.cmd --prefix frontend_web run dev -- --host 127.0.0.1 --port 18740 --strictPort
```

## Health checks

Run these in a separate PowerShell terminal:

```powershell
(Invoke-RestMethod 'http://127.0.0.1:8010/health' -TimeoutSec 10).status
curl.exe -s -o NUL -w '%{http_code}' 'http://127.0.0.1:18740/'
```

Expected output is `ok` and `200`. Both servers should listen only on
`127.0.0.1`. If a port is already in use, do not stop an unknown process; inspect
the listener and choose a different port, updating the React proxy to match.

## Backup and reset precautions

The Task 7 backup contains both synthetic students and Student B's two completed
Loops assessments. The Task 8 checkpoint contains the current five completed
assessments. Do not overwrite either backup with a new empty database or copy an
active SQLite database using ordinary file-copy commands.

If a reset is needed, stop the backend first and preserve the current database
under a new, unused filename before restoring. Never test restoration against
the only demo database. The successful restore drill used a separate throwaway
copy; it did not alter the live database. Restoring the Task 7 backup discards
later Task 8 records. For another drill, use a fresh copy of the selected backup
and verify `PRAGMA integrity_check` and table counts before resuming the demo.

## Stop conditions

- Stop if the configured database path is not the disposable path above.
- Stop if an operation would overwrite the root/application database or the
  known-good backup.
- Do not enable Groq or catalog writes for this rehearsal.
- Do not put credentials in this document, source files, or `VITE_*` variables.
- Use only synthetic student data.

For fresh-database creation and the original demo question sequence, see
[demo setup](demo_setup.md). The startup commands above were checked against
the committed setup guidance; its status-history paragraph may describe an
older checkout and is not the release-status authority.
