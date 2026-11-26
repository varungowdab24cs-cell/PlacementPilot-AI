# React AI Tutor

Protected `/ai-tutor` reuses FastAPI conversation ownership, message persistence
and provider integration. It adds no provider, dependency, streaming, RAG, upload,
voice, scoring or backend idempotency. Tutor guidance does not change official
scores. Streamlit remains available; detailed analytics and news are not migrated.

## Existing API and interface

| Action | Endpoint |
|---|---|
| List owned conversations | GET /chat/sessions |
| Explicit first-send creation | POST /chat/sessions |
| Read owned messages | GET /chat/sessions/{session_id}/messages |
| Explicit send | POST /chat/sessions/{session_id}/messages |

Conversation controls, New conversation, Refresh history, mode and composer are
in the main content area. New conversation selects a local draft; only the first
explicit Send message creates its database conversation. Neither page rendering,
StrictMode, suggestions, switching nor reads create conversations or send messages.
Suggestions fill the draft only. Enter inserts a newline; sending uses the labelled
button. Backend-supported modes are concept, hint, aptitude and programming.

The desktop thread/composer sit side by side. Narrow screens use one column,
bounded message scrolling and a compact empty-history hint beside the composer.
Controls wrap instead of truncating New conversation. Messages distinguish user
and assistant roles. Text renders literally; fenced code uses escaped React text
inside code/pre elements. Arbitrary HTML and Markdown HTML are never executed.
No fabricated replies or fake streaming are shown. Response identifiers can
display a confirmed saved reply while its read-only history refresh is pending;
persisted IDs prevent rendering that reply twice when history arrives.

## Draft and request ownership

The shared tutor workspace lives above routed pages and is scoped to the owned
student and authenticated session generation. It separately retains message text,
mode, pending payload and confirmation for each conversation plus the new draft.
Switching conversations or visiting Dashboard does not overwrite other drafts or
cancel a write. Switching messages uses cancellation, response identity checks and
stale-response guards. Creation/send capture the original conversation, text and
mode before awaiting anything. Per-draft guards prevent repeated clicks from
duplicating writes. A late response does not pull the student back from another
conversation or page.

Reload, logout, expiry or student change loses memory-only authentication, drafts,
mode and recovery state; it does not cancel committed server work. Generation
checks prevent late reads/writes from restoring a previous student's data. No
tokens, drafts or recovery payloads use browser persistent storage.

## Confirmed failures versus uncertain delivery

Inspected backend behavior: the route flushes a user message, calls the provider,
then commits both user and assistant messages together. Its known provider-error
handlers explicitly roll back before returning these exact sanitized responses:

| Status/detail recognized internally | Student feedback |
|---|---|
| 503, AI tutoring is not configured | Tutoring unavailable; ask maintainer to enable it |
| 503, The AI tutoring provider is unavailable | Service unavailable or timed out; try later |
| 502, The AI provider returned an invalid response | Invalid reply; try later |
| 429, AI request rate limit exceeded | Wait before trying again |

Only that exact status/detail allowlist is classified as a rolled-back provider
failure. Raw provider exception strings, credentials or model details are never
displayed or logged by the frontend. The original draft/mode remain editable and
no message is claimed saved. Standard 403/404/422 request rejections also preserve
the draft; missing/foreign history disables sending. After a confirmed creation
and rolled-back send, an explicit retry reuses that conversation; it never creates
another conversation automatically.

Network loss, client timeout/cancellation, unknown errors, malformed/mismatched
success and uncertain creation retain a frozen payload and pause the affected
draft. The shared client's 15-second bound can expire while backend work continues.
Navigation cancellation is not evidence of backend cancellation. Unknown 502/503
responses are not presumed rolled back. No POST is retried automatically.

Refresh history performs reads only. A matching message, even with newer IDs,
could come from another tab/send; an older identical exchange is especially not
proof. The current history API has no client request correlation or persisted
mode, so unknown sends are not automatically unlocked from text matching. Only a
valid direct response's persisted user/assistant identifiers establish this send's
confirmation. Uncertain creation cannot be correlated from titles/timestamps or
newly listed sessions either, and New conversation does not reset its guard.

Other conversations remain usable, and pending drafts remain discoverable. If
delivery cannot be proved, the uncertainty remains explicit for the current
session. Reload/sign-out clears local guards, not server records, and must not be
used as a retry. Backend idempotency/correlation and historical repair are outside
this stage. This policy is deliberately more conservative than the Streamlit
renderer's text-pair history matching; Streamlit was not changed.

## Isolated rehearsal startup

From the project root, create a NEW destination; do not reuse an existing database.
This workflow also includes the existing MCQ, learning-link and coding datasets.

```powershell
.venv/Scripts/python.exe -m scripts.create_demo_database --destination 'C:\Users\varun gowda\Desktop\PlacementPilot-AI\placementpilot-react-tutor-rehearsal-20261126.db'
```

Backend in its own terminal (temporary configuration only):

```powershell
$env:DATABASE_URL='sqlite:///C:/Users/varun gowda/Desktop/PlacementPilot-AI/placementpilot-react-tutor-rehearsal-20261126.db'
$env:JWT_SECRET_KEY = .venv/Scripts/python.exe -c 'import secrets; print(secrets.token_urlsafe(48))'
$env:GROQ_API_KEY=''
$env:GROQ_MODEL=''
$env:CATALOG_ADMIN_API_KEY=''
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 18130
```

Frontend, another terminal from the root:

```powershell
$env:API_PROXY_TARGET='http://127.0.0.1:18130'
$env:VITE_LEGACY_APP_URL=''
npm --prefix frontend_web run dev -- --port 18734
```

Preview: `http://127.0.0.1:18734/ai-tutor`. Check ports first and preserve existing
manual services. Verify backend `/health` and preview `/api/health` return 200.
No provider or admin credentials belong in public Vite configuration or the UI.
The real `.env` is not edited. External AI is disabled in this rehearsal.

## Checks and browser evidence

```powershell
npm --prefix frontend_web test
npm --prefix frontend_web run typecheck
npm --prefix frontend_web run build
git diff --check
```

Tests use synthetic data and mocked provider-success responses only. Coverage
includes first use, render/StrictMode duplicate prevention, explicit creation/send,
suggestions, mode/drafts across navigation, safe code, history switching, confirmed
rollbacks, uncertain creation/send, older identical messages, identity mismatch,
read failures, logout/expiry and late-response/student isolation. The existing
Learning Path logout test now waits for its mocked request to actually start
before resolving it; its assertions are preserved. Backend source is unchanged.

Real browser on 2026-11-26 used only the new database:

1. Registered a synthetic student and signed in to the intended AI Tutor route.
2. Confirmed main-area controls/composer, filled the Two-pointer hint suggestion,
   selected Hint mode and explicitly sent with AI disabled.
3. Observed the real configuration-unavailable error, retained text/mode and no
   fabricated assistant reply. One empty owned conversation remained; the failed
   message was rolled back.
4. Navigated to Dashboard and back; the same draft, mode and error remained.
5. Inspected desktop 1366px and narrow 390px layouts. Composer and mode are usable,
   New conversation wraps without truncation, and no horizontal overflow was
   observed. The empty-history mobile panel was compacted after inspection.
6. Created another local draft, logged out, registered/signed in another synthetic
   student, and saw an empty draft, default concept mode and no previous sessions.

Live provider response verification remains pending: no real provider credentials
or live AI calls were used. Mocked success does not establish provider availability.
Network-loss/race scenarios are automated mocks, not live fault injection. Browser
inspection is not an exhaustive accessibility or cross-browser audit.

Final checks: 118 frontend tests across seven files passed, typecheck and production
build passed, and `git diff --check` passed (all exit 0). No backend source changed;
the Python suite was not rerun for this frontend-only stage. All twelve pre-existing
database files retained identical SHA-256 hashes. The new rehearsal database has
two synthetic students, one conversation owned by the first, zero chat messages,
zero assessment attempts and zero practice records. This confirms the real
configuration failure left no partial messages. Backend/proxy health returned 200
and current tutor source delivery was checked. Both new services remain running;
older manual previews retain their original listener PIDs.
