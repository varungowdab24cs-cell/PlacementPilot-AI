# React frontend — student workspace

This React student workspace lives alongside the retained Streamlit interface.
Committed React routes cover the preparation workflows listed below; detailed
React analytics exists only in the current working copy. Nothing here replaces FastAPI, SQLite, JWTs,
deterministic scoring, atomic assessment recovery, practice resume, or the
adaptive/resource/coding services. Runtime requests use the real FastAPI API;
synthetic responses exist only under `src/test`.

Implemented: responsive shell, registration/sign-in, protected dashboard/profile
routes, account menu/logout, real dashboard reads, supported profile editing, and
benchmark assessments with submission recovery/result review, and Learning Path with
MCQ Start/Resume/Review, curated topic links, and Coding Practice with official
problem links and self-reported outcomes, plus AI Tutor conversation history,
mode/composer and draft recovery. See [AI_TUTOR.md](AI_TUTOR.md) for tutoring
contracts, failure guarantees and AI-disabled rehearsal commands. See [CODING_PRACTICE.md](CODING_PRACTICE.md)
for coding contracts, uncertainty limits and rehearsal commands. See [LEARNING_PATH.md](LEARNING_PATH.md)
for the current practice stage and rehearsal. See
[ASSESSMENTS.md](ASSESSMENTS.md) for that migration and its separate rehearsal.
Working-copy-only detailed analytics is available at `/analytics`, including saved assessment answer
coverage, mastery components, snapshots, experiment pre/post scores and coding
counts. `ANALYTICS.md` and its implementation are untracked local files, absent
from a clean HEAD checkout. Tech News remains a future improvement;
there is no existing news screen or API to migrate.
An optional, labelled new-tab link opens a separately configured legacy app.

For current snapshot distinctions and safe PowerShell startup, use the
[current setup guide](../docs/current_setup.md). Older rehearsal sections below
are historical stage records, not current port availability or verification.

## Toolchain and commands

Inspected host versions: Node 24.15.0, npm 11.12.1. Dependencies are exact-pinned
in package.json and package-lock.json. No Python dependencies were changed.
There is no UI framework, icon package, animation library, query cache, or
production mock server. Use Node 24 LTS or another engine-compatible version.

From the project root, reproducible installation and checks:

```powershell
npm --prefix frontend_web ci
npm --prefix frontend_web run typecheck
npm --prefix frontend_web test
npm --prefix frontend_web run build
git diff --check
```

Initial installation actually used these commands inside `frontend_web`:

```powershell
npm install --save-exact react react-dom react-router-dom
npm install --save-dev --save-exact typescript vite @vitejs/plugin-react vitest jsdom @types/react @types/react-dom @types/node @testing-library/react @testing-library/user-event @testing-library/jest-dom
```

Generated node_modules, dist, coverage, and local environment files are ignored.
The lockfile is source, not an excluded generated build artifact.

## Separate rehearsal backend

Use a NEW filename if the following database already exists. Creation refuses
existing files; never reset/seed a pre-existing database for this rehearsal.

```powershell
.\.venv\Scripts\python.exe -m scripts.create_demo_database --destination 'C:\Users\varun gowda\Desktop\PlacementPilot-AI\placementpilot-web-shell-rehearsal-20261125.db'
$env:DATABASE_URL = 'sqlite:///C:/Users/varun gowda/Desktop/PlacementPilot-AI/placementpilot-web-shell-rehearsal-20261125.db'
$env:JWT_SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
$env:GROQ_API_KEY = ''
$env:GROQ_MODEL = ''
$env:CATALOG_ADMIN_API_KEY = ''
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 18090
```

The JWT secret stays server-side in this terminal. A server restart with a new
secret invalidates earlier sign-ins. No .env or persistent environment is edited.
Check ports first and choose unused alternatives; do not stop unrelated services.

## React preview and public configuration

In a second project-root PowerShell terminal:

```powershell
$env:API_PROXY_TARGET = 'http://127.0.0.1:18090'
$env:VITE_LEGACY_APP_URL = 'http://127.0.0.1:18590'
npm --prefix frontend_web run dev -- --port 18730
```

Open http://127.0.0.1:18730. Register a new synthetic student through the normal
form, then sign in. API_PROXY_TARGET configures Vite's server-side `/api` proxy;
it is not a student-editable backend URL. Browser requests stay same-origin.
No FastAPI CORS change is needed. Proxy targets must be trusted configuration.

VITE_LEGACY_APP_URL is optional public configuration: an absolute HTTP(S) URL
without embedded credentials. It creates a clearly labelled link and never
passes a token between applications. Sign in separately in Streamlit. With no
valid configured URL, explanatory text remains and no dead link is rendered.
Never put JWT/admin/provider/research secrets in any VITE_* variable; Vite makes
such values public. `frontend_web/.env.example` documents names only.

To supply the working legacy link against the SAME rehearsal backend, use a
third project-root terminal:

```powershell
$env:BACKEND_URL = 'http://127.0.0.1:18090'
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 18590 --server.headless true --browser.gatherUsageStats false
```

`npm --prefix frontend_web run preview -- --port 18730` can serve a prior build
locally instead of the dev server. Set API_PROXY_TARGET in that terminal as well.
Public VITE_* values are embedded at build time, so set the optional legacy URL
before `npm --prefix frontend_web run build` when testing that build. Do not run
dev and preview simultaneously on the same port. This is a local review setup,
not deployment infrastructure. A future production host must serve the SPA
fallback for internal routes and forward `/api` to the trusted backend; static
hosting alone cannot supply that proxy. No deployment/default switch is included.

## Authentication and request boundaries

JWTs, profile data, and form drafts are memory-only. No localStorage,
sessionStorage, cookie, refresh-token, or persistent authentication flow is used.
Requests omit cookies and bypass browser response caching. Reloading loses the
token: direct `/dashboard`, `/profile`, and `/assessments` routes resolve to sign-in guidance,
with a URL return parameter restricted to those allowlisted destinations (plus
validated numeric attempt/result parameters for assessments).
External/unknown redirect values fall back to dashboard. Unknown application
routes show a distinct not-found page. Invalid login preserves the destination.

Protected 401s and the server-provided expiry clear credentials, abort requests,
and unmount the student subtree (including profile drafts and loaded data).
An incrementing session generation rejects late responses even if the network
ignores cancellation; a late student-A response cannot enter student-B state.
Explicit logout also removes the pending destination and returns to plain sign-in.
No token is shared with the legacy app. In-memory logout does not revoke already
issued JWTs on the backend; existing backend expiry rules remain unchanged.

All calls have a 15-second bound, component-unmount cancellation, runtime shape
checks, and sanitized errors. There are no automatic retries, including writes.
422 field errors are mapped to known form fields without displaying echoed input
or internal exception text. A failed/uncertain profile save preserves edits;
Reload saved profile explicitly replaces edits with an owned GET response so the
student can check persistence before manually saving again. An interrupted
registration may already have succeeded; try signing in before registering again.

## Endpoint mapping and metric definitions

| Screen/action | Existing endpoint |
|---|---|
| Register | POST /auth/register (name/email/password; backend defaults for other fields) |
| Sign in | POST /auth/login |
| Owned account/profile | GET /students/me |
| Profile save | PATCH /students/me |
| Dashboard metrics/topic evidence | GET /adaptive/mastery |
| Recent completed results | GET /assessments/history |
| Read-only recommended focus | GET /adaptive/recommendations |
| Log out | Local token/state disposal; no invented logout API |

Observed accuracy is the server's correct/assessed count over completed attempts,
including unanswered questions, with MCQ path practice counted once. Estimated
mastery is the server's estimate over classified topics, not accuracy or mastery
across the full catalog. Scope shows classified, assessed, and available MCQ
topics. Null estimates are unavailable/insufficient evidence, not zero. Path
activity completion means finishing practice, not correctness or proficiency.
Detailed definitions are in a keyboard-accessible disclosure. No timing metric,
trend chart, or claim of measured learning improvement is invented.

The history contract does not expose a per-attempt assessed-question denominator;
the recent-results table therefore shows score and answered count separately,
without fabricating a denominator. Aggregate denominator comes from mastery API.
The recent list is read-only; there is no dead result-review action.

Profile edits are limited to full name, department, semester (1–20), preferred
programming language, target company categories, and preparation goals. Backend
validation stays authoritative. Email is displayed as identity text; email,
password, token, and security settings are not editable here.

## Visual and accessibility decisions

Both references were visually inspected on 2026-11-25:
https://fanout.sh/inference-eng and https://sic.rnsit.ac.in/.
Fanout informed compact top navigation, section hierarchy, grouped cards, and a
mobile drawer. RNSIT showed black/white with vivid red accents and bold type.
The app adapts that direction with original branding, a restrained light surface,
accessible dark-red primary actions, and no copied logos, imagery, or page text.

`src/styles.css` defines ordinary CSS tokens: white surfaces, #202126 text,
#62636c secondary text, #c52236 accent, #e4e4e7 borders, 14px cards, 24px base
spacing, 28–32px page headings, and system-font fallbacks (no remote font calls).
Transitions are 150ms and disabled under prefers-reduced-motion. Desktop cards
share grid heights; narrow layouts stack. Below 450px metrics use one column so
"Unavailable" remains readable. Controls have visible focus, labels, and status
or alert regions. The mobile drawer is a native modal dialog with Escape/focus
behavior; Account keeps an accessible name even when its text is visually hidden.

## Verification and remaining scope

Tests cover auth/route return, invalid login, expiry, logout and another student,
late-response rejection, timeout/cancellation, malformed data, dashboard metric
scope/empty/error states, profile payload/save/error preservation, and the drawer.
Mocks are test-only and never establish real-backend/browser verification.

Real-browser rehearsal used the new database: registration, intended-profile
sign-in return, empty dashboard, profile save/retrieval, protected reload,
invalid-login recovery, explicit logout, and second-student isolation were checked.
Desktop (1280px) and narrow (390px) layouts and drawer were inspected. Browser
checks found and led to fixing a missing mobile Account name and wrapping of
"Unavailable" in narrow metric cards. This was not an exhaustive browser or
assistive-technology audit. The initial shell rehearsal used empty metrics and synthetic populated test
fixtures. The later assessment migration verified a real 75% benchmark and
refreshed dashboard/history in its own new database; see ASSESSMENTS.md. No
assessment results were fabricated in either rehearsal database.

Committed React supports the listed preparation workflows; React analytics is
uncommitted. Streamlit remains supported, including analytics. Neither interface
choice switches production deployment or adds Tech News.
