# React learning path and MCQ practice

`/learning-path` is protected and allowlisted for sign-in return. This stage uses
the existing backend; it adds no scoring, completion, mastery, resource writes,
schema changes, or dependencies. Streamlit remains available.

## Contracts and state

| Action | Existing API |
|---|---|
| Read active path, progress and persisted practice state | GET /adaptive/learning-path |
| Start an executable MCQ item | POST /adaptive/learning-path/items/{item_id}/start |
| Resume owned questions and identify practice | GET /assessments/attempts/{attempt_id} |
| Submit or explicitly retry identical retained payload | POST /assessments/{attempt_id}/submit |
| Review or recover saved result | GET /assessments/attempts/{attempt_id}/result |
| Curated topic links | GET /topics/{topic_id}/resources |
| Distinguish first use from missing path after evidence | GET /assessments/history (after path 404 only) |

Path reads never start practice or call recalculation. The backend supplies
topic, difficulty, rationale, question availability, `practice_state`, owned
`attempt_id`, and `result_attempt_id`. Unfinished items appear first. Unsupported
activities and unavailable question sets do not get Start buttons. In-progress
attempts use safe retrieval rather than another launch write; completed items
open their persisted result. Superseded/missing/mismatched content is rejected,
without replacing questions or attempts.

The shared assessment workspace stores a practice item ID with each draft.
Benchmark unanswered rules stay unchanged; practice requires every question to
be answered both in the workspace and backend. Completion means finishing
practice, not correctness or proven mastery. Submission/recovery uses the same
frozen payload, explicit identical retry, and result GET as benchmarks. No timing
measurements are invented. Backend atomicity and once-only evidence remain the
authority. Successful result reads/submissions invalidate path, dashboard and
assessment-history reads; this refresh does not repeat scoring or completion.

Launching has a synchronous busy guard, including under StrictMode. If delivery
or safe validation cannot be confirmed, another launch is disabled until a
successful fresh path read. The student then acts on persisted Start/Resume/Review
state. There is no automatic write retry. Start is only an explicit button action.

Drafts and positions are retained separately by student/attempt during internal
navigation; switching never discards another draft or overwrites pending payloads.
Reload, logout or expiry loses in-memory selections, positions and retained
payloads. After sign-in, path discovery retrieves the same linked attempt with
empty selections and a clear notice. Authentication uses memory only. Logout and
student changes invalidate requests and the entire workspace. Old responses
cannot repopulate another student's state.

Learning links are deduplicated by topic within each path load. Individual topic
failures do not hide other topics' links. Empty resources and failures differ.
Only validated HTTP(S) destinations without credentials are rendered, in a new
tab with `noopener noreferrer`. Reads/opening links do not record completion.
Content and question review remain current-catalog views, not historical
snapshots. External availability remains a point-in-time property.

## Rehearsal startup (project root, separate PowerShell terminals)

The destination below was created for this stage. Use a NEW absolute filename
for another rehearsal; creation refuses existing destinations. No pre-existing
application, demo or rehearsal database should be reused for automated checks.

```powershell
.venv/Scripts/python.exe -m scripts.create_demo_database --destination 'C:\Users\varun gowda\Desktop\PlacementPilot-AI\placementpilot-react-path-rehearsal-20261126.db'
```

Backend, terminal-local configuration only:

```powershell
$env:DATABASE_URL='sqlite:///C:/Users/varun gowda/Desktop/PlacementPilot-AI/placementpilot-react-path-rehearsal-20261126.db'
$env:JWT_SECRET_KEY = .venv/Scripts/python.exe -c 'import secrets; print(secrets.token_urlsafe(48))'
$env:GROQ_API_KEY=''
$env:GROQ_MODEL=''
$env:CATALOG_ADMIN_API_KEY=''
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 18110
```

Frontend, from the project root in another terminal:

```powershell
$env:API_PROXY_TARGET='http://127.0.0.1:18110'
$env:VITE_LEGACY_APP_URL=''
npm --prefix frontend_web run dev -- --port 18732
```

Public preview: `http://127.0.0.1:18732`. No secrets belong in `VITE_*` variables.
Check ports before starting; never stop unrelated services. Sandboxed Windows
processes can listen but time out; verify both backend `/health` and proxy
`/api/health`, and distinguish that environment issue from application failures.

## Verification and manual checks

```powershell
npm --prefix frontend_web test
npm --prefix frontend_web run typecheck
npm --prefix frontend_web run build
git diff --check
```

Synthetic mocked tests cover first use, path failures/expiry, start uncertainty,
duplicate launch, safe resume, draft/position preservation, all-answer completion,
result review, missing/foreign/superseded/mismatched attempts, frozen payloads,
topic link deduplication/empty/error/unsafe URLs, and logout/late-response isolation.
These do not establish live concurrency, fault injection or provider availability.
The existing backend's ownership, atomicity and concurrency tests are unchanged.
Final frontend checks: 67 tests passed across five files; typecheck and production
build passed. No backend source changed, so the Python suite was not rerun for
this stage. `git diff --check` passed. SHA-256 comparisons confirmed all ten
pre-existing application/demo/rehearsal database files remained unchanged.

Real browser on 2026-11-26, against this new database:

1. Registered and signed in a synthetic student; first-use path linked to React
   Assessments without creating a path or attempt.
2. Completed Python Programming / Loops / easy (four questions). Deliberate
   choices produced 3/4 correct, 75%, with complete server result review.
3. Read the actual six medium MCQ recommendations and opened the Python
   documentation link from the Loops learning-links disclosure in another tab.
4. Started Loops practice (attempt 2), answered one question, moved to question 2,
   returned to Learning Path and resumed attempt 2 with the same answer/position.
5. Answered every practice question with three correct and one deliberately wrong.
   Observed 75%, full review, and persisted 1/6 completion (16.67%).
6. Dashboard showed 6/8 observed accuracy (75%), 81.3% displayed estimated mastery,
   1 classified / 1 assessed / 6 available topics, and one completed MCQ activity.
7. Reloaded Learning Path, signed in again and reviewed the same saved result.
8. Started Arrays (attempt 3), selected one answer, navigated, reloaded and signed
   in. Resume retrieved attempt 3 with empty selections, question 1 and the
   lost-selection notice. This attempt is intentionally left unfinished.
9. Inspected desktop 1366px and narrow 390px layouts, wrapped activity cards and
   mobile drawer. Viewport override was reset. This is not an exhaustive
   accessibility or cross-browser audit. A browser radio-check action failed
   once; selecting the visible label succeeded without changing application code.

For additional manual checks, use a synthetic account and confirm an incomplete
practice cannot submit; navigate between multiple drafts; inspect empty/unavailable
states using appropriate disposable fixtures. Lost-write responses, conflicting
retries, stale recommendations and cross-student late responses are regression
tested with mocks, not live network fault injection in this rehearsal.

Coding Practice is now available; see [CODING_PRACTICE.md](CODING_PRACTICE.md).
AI Tutor is available separately; see [AI_TUTOR.md](AI_TUTOR.md). Detailed analytics
and news remain outside this React stage. No historical records are repaired and no mastery effectiveness is claimed.
