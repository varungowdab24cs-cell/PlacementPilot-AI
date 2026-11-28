# Analytics migration and verification

The protected `/analytics` route completes the existing student workflow migration
to React. Desktop and mobile navigation include Analytics, and sign-in return
destinations allowlist that route. The current FastAPI backend is unchanged.

## Existing API mapping

| Data | Endpoint |
|---|---|
| Accuracy, scope and mastery components | GET /adaptive/mastery |
| Coding outcome counts | GET /dsa/practice/stats |
| Pre/post scores, assessment coverage and mastery snapshots | GET /research/student-analytics |
| Saved result review | Existing /assessments?result=ID route |

Analytics performs reads only. Refresh explicitly reloads all three sources.
Transport timeouts, cancellation, runtime validation and session-generation
isolation use the existing shared client. A failed source hides the combined
report and offers refresh rather than displaying incomplete totals.

Percentages and counts come from the server. Unavailable values remain distinct
from zero. Topic accuracy is a mean of attempt percentages, while overall accuracy
is question-weighted. Completion is distinct from correctness. Mastery snapshots
display only sufficient evidence. Coding outcomes retain their self-reported
qualification. Timing metrics and claims of measured learning improvement are
not introduced. Tables preserve exact denominators and support horizontal
scrolling on narrow screens.

Legacy Settings only exposed read-only backend configuration and sign-out.
React keeps backend configuration server-side and provides sign-out in Account.
Streamlit remains available for compatibility. Tech News is a future improvement,
not an existing workflow to migrate. This change does not deploy the application
or remove Streamlit.

## Checks on 2026-11-27

- Python suite: 238 passed, one existing Starlette deprecation warning.
- React suite: 124 passed across eight files.
- TypeScript checks and production build passed.
- Real HTTP rehearsal through Vite's proxy passed: registration/sign-in, safe
  questions without answer keys, two 75% benchmarks, duplicate-submit recovery,
  saved result retrieval, 6 correct / 8 assessed analytics, 3 / 4 answer coverage
  per attempt, learning-path/coding/tutor reads, all seven SPA routes and
  second-student data isolation (including 404 for another student's result).
  These temporary HTTP smoke-test services were stopped after the check.
- Analytics regression coverage: protected route, exact saved denominators,
  read-only requests, result links, unavailable versus zero, sanitized failures,
  refresh, expired-session cleanup and malformed response rejection.
- The first Python run had one legacy Streamlit render timeout (three-second
  AppTest limit). Its targeted rerun passed all four tests, and a full rerun
  passed all 238 tests without modifying that test or raising its timeout.

Automated React tests use mocks. Browser visual/interactions and live AI provider
success are not verified by those tests. External AI is disabled in rehearsal.

## Manual rehearsal

Recommended: run this single command in your own project-root PowerShell terminal:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_manual_rehearsal.ps1
```

It starts both services, checks the frontend and API proxy, and prints the URL
only when ready. Keep that terminal open; press Enter when finished to stop
both processes. The execution-policy override applies only to this invocation.
The launcher reuses the separate rehearsal database without resetting it, and
loads missing curated coding entries without replacing existing resources.
It now uses existing backend Groq settings by default. Pass `-DisableAI` for
an explicitly offline rehearsal. The alternative commands below disable AI.
If ports are occupied, pass `-BackendPort 18142 -FrontendPort 18742`.
The separate-terminal commands below remain an alternative.

A separate `placementpilot-migration-check-20261127.db` was created with the demo
dataset. It contains synthetic verification records. Existing application and
rehearsal databases must not be reset to repeat this check.

From the repository root, start the backend in one PowerShell terminal:

```powershell
$env:DATABASE_URL='sqlite:///C:/Users/varun gowda/Desktop/PlacementPilot-AI/placementpilot-migration-check-20261127.db'
$env:JWT_SECRET_KEY = .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(48))'
$env:GROQ_API_KEY=''
$env:GROQ_MODEL=''
$env:CATALOG_ADMIN_API_KEY=''
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 18140
```

Start React in a second terminal:

```powershell
$env:API_PROXY_TARGET='http://127.0.0.1:18140'
$env:VITE_LEGACY_APP_URL=''
npm --prefix frontend_web run dev -- --port 18740
```

Open http://127.0.0.1:18740 and register a fresh test student. Check registration,
sign-in, assessment submission/result review, learning path Start/Resume/Review,
coding links and self-reported outcomes, tutor draft retention on unavailable AI,
analytics refresh, profile updates and logout. Repeat at mobile width and confirm
another student sees no previous student's data. Reloading requires sign-in,
as documented for the existing memory-only token policy.

If either port is occupied, choose unused ports and update API_PROXY_TARGET.
These commands leave the services running in your own terminals for manual use.
