# React benchmark assessments

This migration adds protected `/assessments` navigation, setup, answering,
submission recovery, complete result review, and dashboard-history reopening.
Learning Path and linked MCQ practice are now supported by the same workspace;
see [LEARNING_PATH.md](LEARNING_PATH.md). Coding Practice is available separately; see [CODING_PRACTICE.md](CODING_PRACTICE.md).
AI Tutor and analytics are available separately; see [AI_TUTOR.md](AI_TUTOR.md)
and [ANALYTICS.md](ANALYTICS.md). News remains outside this stage. Streamlit
remains working. FastAPI scoring, transactions,
ownership, adaptive formulas, and idempotency were not changed.

## State and request rules

The assessment workspace lives above routed pages and is scoped to the owned
student profile and authenticated session generation. Drafts are separate by
student/attempt ID and retain answers by question ID plus position during internal
navigation. Starting another benchmark preserves earlier drafts; it never silently
clears them. Pending submissions remain separately available. Logout/expiry
invalidates the workspace; late responses cannot restore another student's data.
JWTs, drafts, and retained payloads use no browser persistent storage.

Reload loses authentication and unsaved answers. A known positive attempt ID can
retrieve owned safe questions through GET, with current catalog content and
empty answers after session loss. Completed attempts instead retrieve the saved
result. Linked path-practice attempts now use the same answering/recovery implementation,
with a distinct Practice label and all-questions-answered requirement.
There is no unfinished-benchmark discovery API, and the interface does
not claim otherwise. `/assessments?attempt=123` and `?result=123` are supported;
only these numeric parameters on the allowlisted route survive the sign-in
return flow. External redirects and extra redirect parameters are rejected.

Subject changes reset topic, difficulty, and count. Topic/difficulty changes reset
count. Questions come from the real filtered catalog in its existing first-N ID
order. A filter key prevents stale responses from enabling a mismatched start.
Zero matches disables creation; one or multiple matches have a bounded count.
This is not balanced sampling or a validated diagnostic instrument.

Creation and start happen only in explicit event handlers with synchronous
workspace locks, never effects. A created definition ID is retained while start
runs. Lost/malformed responses may mean a write already persisted: no automatic
create/start retry is offered. The student can retrieve a known attempt, check
completed history, or explicitly acknowledge possible duplicate records before
returning to setup for a new benchmark. When the start response itself is lost,
the current APIs cannot discover that unfinished attempt's unknown ID.

Prompts/options are literal React text with preserved newlines and indentation;
no Markdown HTML or executable HTML is used. Answer selection uses option values
associated with question IDs. Explicit Clear answer removes an answer; a real
option named "Not answered" is still a selectable answer. Unanswered benchmarks
are allowed and use all assessed questions in the backend denominator. No
per-question timing or invented assessment duration is submitted.

On explicit submit, answers are structurally normalized by sorted question ID,
unanswered entries omitted, and the payload/array/entries frozen. Selected text
is preserved; answer normalization/comparison/scoring stays in FastAPI. The
backend's optional timing field is omitted consistently (default unavailable 0).
Editing is locked while a retained payload awaits confirmation. Page navigation
does not cancel the workspace write or lose the retained payload.

After a timeout, interrupted send, malformed response, or 5xx, recovery first
performs an owned result GET. It never automatically repeats the POST. Unresolved
submissions expose Check saved result and Retry identical submission. The latter
uses the original frozen payload. Explicit retries are serialized. Definitive
404/409/422 responses retain the payload but block further writes; 409 can recover
an already-completed conflicting result without overwriting it. Unresolved
historical inconsistencies require support; no records are repaired or fabricated.
Protected 401 follows centralized expiry cleanup, so the memory-only payload is
lost and known-ID retrieval is needed after reauthentication.

## Existing endpoint mapping

| Action | Endpoint |
|---|---|
| Subject/topic filters | GET /subjects; GET /topics?subject_id=… |
| Matching safe questions/count | GET /questions?subject_id=…&topic_id=…&difficulty=… |
| Explicit create, then start | POST /assessments; POST /assessments/{assessment_id}/start |
| Safe known-ID retrieval | GET /assessments/attempts/{attempt_id} |
| Explicit submit/identical retry | POST /assessments/{attempt_id}/submit |
| Review/recovery | GET /assessments/attempts/{attempt_id}/result |
| Completed history | GET /assessments/history |
| Refreshed dashboard metrics | Existing /adaptive/mastery and /adaptive/recommendations GETs |

The API client now distinguishes assessment conflicts/incomplete results from
registration email conflicts, without exposing raw internal exceptions. Runtime
validators reject missing/malformed questions, inconsistent result counts, or
mismatched attempt IDs. No alternate questions or answer keys are fabricated.

Review displays server score, correct count from server topic counts, all assessed
questions/options, selected/unanswered state, correct answers, and explanations.
The same result schema supports first submit, identical retry, and GET. Catalog
content is current, not historical evidence. Successful completion increments a
read-refresh revision so a mounted dashboard/history also refreshes. Recent-result
links reopen review within React. No dead learning-path buttons are introduced.

Question/result/recovery headings receive focus on view changes. Native radio,
select, button and link controls provide keyboard operation. Counts and request
states are announced, and narrow layouts wrap options/navigation/review content.
The existing reduced-motion policy remains in force.

## Rehearsal startup (PowerShell, project root)

Port 18730 was already serving the earlier preview, so it was not stopped or
retargeted. This stage uses a new database and ports 18100/18731. Creation below
was run once; choose a NEW name if the file already exists.

```powershell
.\.venv\Scripts\python.exe -m scripts.create_demo_database --destination 'C:\Users\varun gowda\Desktop\PlacementPilot-AI\placementpilot-react-assessment-rehearsal-20261125.db'
$env:DATABASE_URL='sqlite:///C:/Users/varun gowda/Desktop/PlacementPilot-AI/placementpilot-react-assessment-rehearsal-20261125.db'
$env:JWT_SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
$env:GROQ_API_KEY=''
$env:GROQ_MODEL=''
$env:CATALOG_ADMIN_API_KEY=''
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 18100
```

Separate project-root terminal:

```powershell
$env:API_PROXY_TARGET='http://127.0.0.1:18100'
$env:VITE_LEGACY_APP_URL=''
npm --prefix frontend_web run dev -- --port 18731
```

No new dependencies were needed. Tests/build from project root:

```powershell
npm --prefix frontend_web test
npm --prefix frontend_web run typecheck
npm --prefix frontend_web run build
git diff --check
```

## Verification and manual steps

On 2026-11-25, actual browser registration/sign-in used the NEW rehearsal DB.
Select Python Programming / Loops / easy / 4 questions. In catalog order choose
`[2, 4, 6]`, `continue`, `0`, and deliberately incorrect `2` on the last question.
Select and Clear answer first to check the counts, then reselect the intended
answer. Navigate to Dashboard and back midway: answers and question position
must remain. Submit once: expected and observed score was **75%, 3/4 correct,
4 answered, 0 unanswered**. All four review entries showed full prompt/options,
selected/correct answers and explanations. Dashboard refreshed to 75%, 3/4,
one assessed topic and insufficient mastery evidence; its result link reopened
the saved review inside React. A 390px review viewport and multiline code prompt
were inspected. No results were inserted/edited directly in SQLite.

For manual recovery checks, keep an attempt ID. Reload and sign in, then use the
known-ID retrieval form or route; an incomplete attempt has no restored unsaved
answers. A completed ID opens its saved result. Lost-response/cancellation,
conflicting retry, and foreign-attempt cases are covered by synthetic frontend
tests; network faults were not injected into the live browser rehearsal. These
tests do not establish live-provider or exhaustive browser/a11y verification.
