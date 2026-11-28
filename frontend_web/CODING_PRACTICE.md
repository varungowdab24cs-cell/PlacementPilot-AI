# React Coding Practice

This stage adds protected `/coding-practice`, named topic/platform filters,
backend recommendations, official links, explicit outcome reporting, history and
record statistics. It retains Streamlit and uses the existing FastAPI contracts.
No backend, dependency, recommendation policy or mastery formula changed.

## Existing endpoint mapping

| Action | Endpoint |
|---|---|
| Catalog, qualified topic names | GET /dsa/problems |
| Ordered recommendations | GET /dsa/problems/recommendations?limit=30 with optional platform/topic_id/difficulty |
| Missing history problem metadata | GET /dsa/problems/{resource_id} |
| Explicit report | POST /dsa/problems/{resource_id}/attempts |
| Owned records | GET /dsa/practice/history |
| Owned outcome counts and reported time | GET /dsa/practice/stats |

Omitting difficulty requests automatic selection. Explicit easy/medium/hard
overrides automatic difficulty without frontend fallback. React preserves backend
order, recommendation reasons, preferred difficulty, coverage fallback and
previously self-reported solved-review flags. It does not reproduce ranking or
mastery logic. Topic choices come from catalog IDs mapped to subject-qualified
names; students do not enter numeric IDs. New discovery and outcome reporting
support LeetCode and CodeChef. Codeforces remains a compatibility metadata type
for saved history, never a new problem card, platform choice or outcome form.
Catalog/recommendation reads exclude it; explicit Codeforces discovery queries
and new outcome requests receive 422 with no substitute or write. Historical
owner-filtered records/statistics and public direct catalog metadata remain
available without deleting resources or changing old records.

Reads are independently cancellable and ignore stale responses. Catalog failure,
empty catalog, restrictive filters, recommendation failure, history/statistics
failure and expired authentication have distinct handling. History stays accessible
when recommendations are empty. Unavailable counts are never replaced with zero.
History resolves actual titles/platforms through catalog reads, with an explicit
metadata-unavailable state for inaccessible historical resources.

## Reporting and recovery limits

Supported outcomes are `attempted`, `solved`, `need_help`, and `skipped`.
Optional solving time is a self-reported non-negative integer in seconds. Blank
means null; zero remains a reported value. No solving timer, code execution,
automatic judging, or external-account verification is implemented. Opening an
official link is a normal secure new-tab link and performs no application write.
Descriptions render as text, never executable HTML. Invalid HTTP(S) destinations,
credentials in URLs and unsafe schemes are rejected by runtime validation.

Per-problem form drafts live above the router, scoped to the authenticated student
and session generation. Internal navigation keeps them. Logout, expiry, student
change and reload clear them. Generation checks prevent late reads/writes from
updating a different student's screen. Tokens and drafts use no persistent storage.

Only explicit Save outcome sends a POST. A synchronous per-problem sending guard
blocks duplicate clicks; it is not a backend idempotency guarantee. Success requires
a parsed confirmation matching resource, topic, outcome, time and unverified
self-reported source. Confirmed success refreshes recommendations, history and
statistics, locks that form and offers an explicit separate-new-report action.
Reading refreshed history never sends a report.

404 and 422 rejections keep the editable draft with an actionable message. Timeout,
cancellation, malformed/mismatched success or other uncertain failures preserve
the original frozen payload and pause that problem's report for this session.
There is no automatic or identical-write retry. Read-only history refresh does
not unlock it or treat a vaguely matching entry as proof of delivery. Pending
reports remain visible even when filters hide their problem cards.

The endpoint now commits the outcome and required adaptive updates atomically.
Pre-commit failures roll back both; unexpected failures return sanitized 503.
A lost response after successful commit can still mean the report exists.
There is no backend idempotency, and the client continues to treat unknown
delivery conservatively, including 503 responses. Reload/sign-out clears local uncertainty,
not saved records; it must not be used as a write retry. Historical records are
not rewritten. API timestamps without an offset are displayed as backend time
with timezone explicitly unspecified, instead of inventing browser-local meaning.

Statistics retain backend semantics: each outcome count is a count of records,
not distinct problems. Average reported time uses records with non-null reported
seconds, including zero. Counts and times are not evidence of verified external
submissions or proficiency. Coding reports are separate from scored MCQ practice
and path-item completion. Existing backend evidence policy remains authoritative.

## Catalog limitations

Committed HEAD has twelve coding problems: six LeetCode and six CodeChef,
covering Arrays, Stacks and Python Loops. It has no Codeforces or hard problems;
explicit Codeforces discovery is rejected with 422, and unsupported Hard
combinations return no matches. Local-only additions add two LeetCode Hard
problems (Arrays/Stacks), for fourteen entries. See [snapshot status](../docs/current_setup.md). Editorial difficulty is not a platform rating or cross-platform
equivalence. HEAD retains the older prominent provisional warning. The accepted working-copy
presentation uses concise CodeChef guidance with full verification details in
the disclosure. Do not restore the intrusive warning as a follow-up task.
Only page titles were checked for provisional entries; statement access was not verified.
This migration makes no claim that all CodeChef statements were reviewed, or that
external destinations will remain available. No live website requests run in tests.

## New isolated rehearsal and preview

From the project root, use a NEW absolute destination. The creation command refuses
existing files and includes MCQs, topic links and coding resources without students.

```powershell
.venv/Scripts/python.exe -m scripts.create_demo_database --destination 'C:\Users\varun gowda\Desktop\PlacementPilot-AI\placementpilot-react-coding-rehearsal-20261126.db'
```

Backend terminal (terminal-local configuration; do not edit `.env`):

```powershell
$env:DATABASE_URL='sqlite:///C:/Users/varun gowda/Desktop/PlacementPilot-AI/placementpilot-react-coding-rehearsal-20261126.db'
$env:JWT_SECRET_KEY = .venv/Scripts/python.exe -c 'import secrets; print(secrets.token_urlsafe(48))'
$env:GROQ_API_KEY=''
$env:GROQ_MODEL=''
$env:CATALOG_ADMIN_API_KEY=''
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 18120
```

Separate frontend terminal, also from the project root:

```powershell
$env:API_PROXY_TARGET='http://127.0.0.1:18120'
$env:VITE_LEGACY_APP_URL=''
npm --prefix frontend_web run dev -- --port 18733
```

Use `http://127.0.0.1:18733/coding-practice`. Check available ports before startup;
do not stop unrelated services. Backend `/health` and preview `/api/health` must
both return 200. No credentials or secrets belong in public Vite configuration.

## Verification

```powershell
npm --prefix frontend_web test
npm --prefix frontend_web run typecheck
npm --prefix frontend_web run build
git diff --check
```

Synthetic mocked tests cover named filters, explicit/automatic difficulty,
stale reads, fallback/provenance/warnings, safe links and literal descriptions,
empty/error states, independent history/statistics, valid reports, duplicate clicks,
validation, uncertain/malformed/mismatched confirmations, read-only refresh, drafts,
authentication, logout/student isolation and late responses. No runtime mocks exist.

Real-browser rehearsal on 2026-11-26 used only the new database:

1. Registered a synthetic account and signed in, returning to Coding Practice.
2. Selected LeetCode / Data Structures / Arrays / Automatic; backend returned
   Running Sum of 1d Array and Two Sum in that order.
3. Opened Running Sum via its official link in a separate tab. Browser title and
   official destination were observed; this is separate from exhaustive external
   statement/access verification. No code or external account was submitted.
4. Explicitly recorded one `attempted` outcome with a deliberate 120 self-reported
   seconds (synthetic rehearsal input, not an instrumented measurement). History
   and statistics refreshed to one unverified record, zero solved/help/skipped,
   and 120s average reported time. Database inspection confirmed exactly one record.
5. Explicit Hard gave zero recommendations while the named history stayed visible.
6. Inspected CodeChef's visible provisional warning, mobile navigation and cards
   at 390px, and desktop at 1366px. Narrow content width equalled client width;
   no horizontal overflow was observed. This is not a full accessibility audit.
7. Reloaded and signed in again; the same saved history and statistics returned.

Failure delivery and races were tested with mocks, not live network fault injection.
No live AI provider was used. The old previews were left running; no pre-existing
application/demo/rehearsal database was used for new verification writes.

Final checks passed: 90 frontend tests across six files, typecheck, production
build, and `git diff --check` (all exit 0). No backend source changed, so Python
tests were not rerun for this frontend-only stage. All eleven pre-existing database
files had identical before/after SHA-256 hashes. The rehearsal database contains
exactly one unverified `attempted` report with 120 reported seconds, and no
assessment attempts. New backend/proxy health checks returned 200 and the latest
Coding Practice source was confirmed served. Services are intentionally left running.

AI Tutor is now available; see [AI_TUTOR.md](AI_TUTOR.md). Detailed analytics and
Tech News remain outside this React migration stage.
