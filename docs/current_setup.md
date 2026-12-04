# Current setup and snapshot status — 2026-11-28

Source baseline: `18f339d89e72bbd6c87fb72f9da59d894e5decdd` (F1–F3).
This guide reconciles that committed snapshot with the current uncommitted work.
Commands below were inspected against scripts/manifests for this documentation
pass, not executed. Port numbers are examples, not availability claims.

## Frontends and prerequisites

React is a separate development student workspace: authentication/profile,
dashboard, assessments/recovery, learning paths/resume/resources, coding practice
and tutor are committed. Streamlit remains a supported alternative, including
student analytics. Neither choice changes the backend or switches a production
deployment. React `/analytics`, its contracts/tests and label/presentation changes
are working-copy-only; a clean clone of this HEAD does not include them.
Tech News is absent and safely deferred.

Use Python 3.12 for the documented demo question assumptions and the project's
`.venv`; use Node 24 LTS and npm for the pinned React/Vite toolchain. From the
project root, initial dependency setup (writes environment/dependency files) is:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm --prefix frontend_web ci
```

These are installation instructions, not actions performed for this prose pass.
Configure backend-only secrets privately; never put them in `VITE_*` variables.
Do not overwrite an existing `.env`. `JWT_SECRET_KEY` needs at least 32 characters.

## Fresh disposable demo: PowerShell

All examples use PowerShell, not Command Prompt (`cmd.exe`). In Command Prompt,
environment assignment uses `set NAME=value`; do not paste `$env:` syntax there.
Choose unused ports before starting; for example inspect
`Get-NetTCPConnection -State Listen`. Do not terminate unrelated listeners.

Terminal A, from the project root: choose a **new** absolute destination. This
creation command writes a new database; it refuses existing destinations and
the configured/root application database. Never reset or reuse a rehearsal file.

```powershell
$demoDb = Join-Path ([System.IO.Path]::GetTempPath()) ('placementpilot-demo-' + [guid]::NewGuid().ToString('N') + '.db')
.\.venv\Scripts\python.exe -m scripts.create_demo_database --destination $demoDb
if ($LASTEXITCODE -ne 0) { throw 'Demo creation failed; do not start the backend.' }
$env:DATABASE_URL = 'sqlite:///' + $demoDb.Replace('\', '/')
$env:JWT_SECRET_KEY = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
$backendPort = 8010 # choose an unused port
.\.venv\Scripts\python.exe -c "import os,uvicorn; os.environ.update(GROQ_API_KEY='',GROQ_MODEL='',CATALOG_ADMIN_API_KEY='',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1'); uvicorn.run('backend.app.main:app',host='127.0.0.1',port=int(__import__('sys').argv[1]))" $backendPort
```

The Python wrapper sets blank server keys before application imports, including
on PowerShell versions where empty environment assignments remove a variable
and could otherwise fall back to `.env`. It disables external AI and catalog
writes for this demo. Backend startup initializes/additively updates the chosen
database; registration and student actions also write it. Keep terminal A running.

Terminal B, from the project root; match terminal A's selected backend port:

```powershell
$env:API_PROXY_TARGET = 'http://127.0.0.1:8010'
npm --prefix frontend_web run dev -- --port 18740
```

Open the selected React port and register a synthetic account normally. Keep B
running. Vite forwards `/api` to the backend, stripping that prefix. If desired,
terminal C runs the retained Streamlit UI against the **same** backend:

```powershell
$env:BACKEND_URL = 'http://127.0.0.1:8010'
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8510
```

Keep C running while using Streamlit; sign in there separately. Stop only your
own terminals with Ctrl+C. Environment settings above are terminal-local.
Reload may require sign-in because tokens are memory-only; saved backend results
are separate from unsaved selections/drafts. See [demo filters](demo_setup.md).

For deployment, `npm --prefix frontend_web run build` produces static assets;
`run preview` is a local inspection server, not a deployment design. Static
hosting needs SPA route fallback and a reverse proxy for `/api`, or an explicitly
designed API origin/CORS arrangement. Vite's development proxy is not embedded
in the built bundle. Backend `CORS_ORIGINS` is configurable; do not use wildcard
origins as a substitute for matching deployment configuration.

## Additive loading is a different operation

Fresh demo creation includes questions and resources, without student history.
For a deliberately selected existing database, preview first (no data write):

```powershell
.\.venv\Scripts\python.exe -m scripts.load_coding_problems --database 'C:\absolute\selected-copy.db' --dry-run
```

Only an explicit `--apply` writes additive catalog/schema changes; conflicts
abort rather than overwrite records. See [coding loader boundaries](external_coding_practice.md).
Do not apply automatically to application/rehearsal databases or reset them.

`scripts/start_manual_rehearsal.ps1` and `scripts/run_rehearsal_backend.py` are
untracked, working-copy-only helpers. The launcher targets a fixed existing
rehearsal name, applies a loader, and enables configured AI unless `-DisableAI`
is given. Do not blindly run it. The committed commands above are the alternative.

## Catalog, evidence and historical compatibility

Committed catalog: 72 MCQs, six topics, four questions per topic/difficulty;
12 learning links; 14 coding problems (eight LeetCode, six CodeChef), including
LeetCode Hard problems for Arrays and Stacks. Other topic/platform/difficulty
combinations may have no matching problem. Difficulty is editorial except where platform labels
are explicitly recorded; coverage is not a cross-platform rating equivalence.

F3 limits discovery/new outcome reports to LeetCode/CodeChef. Explicit Codeforces
discovery or new outcome requests return 422. Existing Codeforces records,
statistics and public metadata remain reviewable; nothing is deleted.
F2 commits each coding outcome and required adaptive changes atomically.
It adds no idempotency: a response lost after commit is still uncertain. Do not
automatically repeat outcome writes. Reading similar history is not delivery proof.

F1 supersedes active paths when recalculation has no recommendation candidates,
without creating empty replacements. Ordinary reads do not repair old stale
paths. Historical results remain; unfinished practice on superseded paths follows
existing 409 rules. An empty focus does not prove all topics were assessed/mastered.

Mastery remains `M = 0.6A + 0.2C + 0.2P`, normalized over available components;
default classification needs two completed topic attempts. Overall observed
accuracy includes unanswered assessed questions; estimated mastery averages only
classified topics. Completion means finishing activity, not correctness or
proficiency. Legacy assessment timing is unavailable, not measured solving time.
See [precise metric definitions](student_metrics.md) and
[path lifecycle](mcq_learning_path.md). No learning-effectiveness claim is made.

## Tutor, presentation and verification limits

Live tutor availability requires backend-only `GROQ_API_KEY` and `GROQ_MODEL` and
working provider/network access. Offline tutoring failures must retain drafts;
core preparation does not require live AI. Historical local saved replies are
not current provider/model/quota/latency verification.

React and Streamlit use concise CodeChef guidance: "Read the full problem
statement on CodeChef", with the historical verification qualification inside
expandable details. This does not establish that all statements were reviewed.
React disables choices absent from the loaded catalog and reports compatible
filter resets when platform/topic changes invalidate a selection.

Historical verification sections in feature docs describe their named stages and
rehearsals; their counts are not current results. The latest verification pass
used exact HEAD, genuine API assessment setup and browser checks of empty focus,
saved results, a coding outcome/relogin, legacy history and regenerated paths.
The supplied follow-up confirms Streamlit's supported platform dropdown manually.
React screenshots at 390 × 844 support the visible layouts only. Still pending:
empty-focus reload/sign-in persistence; full browser account isolation for private
history/drafts; mobile menu, lower coding controls and whole-page horizontal
overflow. No complete interaction or live-provider sign-off is claimed.

For explicit-path, read-only validated rehearsal startup, see
[rehearsal startup](rehearsal_startup.md). The launcher no longer creates or
loads a database implicitly; create a fresh database separately before use.
