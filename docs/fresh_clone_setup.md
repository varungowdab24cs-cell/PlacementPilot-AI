# Run an expanded-curriculum clone on Windows

Use PowerShell, Python 3.12, Git, and Node.js 24 with npm. Clone the repository
first; `git pull` updates an existing clone. Installed dependencies, local secrets,
and student databases are deliberately excluded from Git.

## First installation

```powershell
git clone https://github.com/varungowdab24cs-cell/PlacementPilot-AI.git
cd PlacementPilot-AI
python -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Python environment creation failed.' }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
npm --prefix frontend_web ci
if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
npm --prefix frontend_web run build
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
```

Create the environment **inside this clone**. A virtual environment in another
checkout does not satisfy the launcher. Activation is optional because these
commands use its Python executable explicitly. Package installation requires
network access to the configured Python/npm registries and sufficient disk space.

## Create the curriculum database once

```powershell
$curriculumDb = Join-Path (Get-Location).Path 'curriculum-local.db'
.\.venv\Scripts\python.exe -m scripts.create_curriculum_database --destination $curriculumDb
if ($LASTEXITCODE -ne 0) { throw 'Database creation failed; inspect the error.' }
.\.venv\Scripts\python.exe -m scripts.validate_demo_database --database $curriculumDb --curriculum
if ($LASTEXITCODE -ne 0) { throw 'Curriculum validation failed.' }
```

Creation refuses existing files. On later runs, reuse the database with the
startup command below instead of creating it again. The expanded catalog contains
132 questions across 11 topics, including 96 curriculum questions across eight
topics and two distinct 30-question forms. New databases contain no accounts;
register a new student in the website. Old accounts and history require their
original database and are not restored by cloning Git.

## Start the website

From the clone root, on every run:

```powershell
.\scripts\start_manual_rehearsal.ps1 -DatabasePath (Join-Path (Get-Location).Path 'curriculum-local.db') -Curriculum -BackendPort 18290 -FrontendPort 18790 -DisableAI
```

Open <http://127.0.0.1:18790> after the launcher prints `Ready`. Keep its terminal
open; press Enter there when finished to stop its services. If either port is
occupied, choose two unused ports and open the chosen frontend port. The launcher
validates the database and generates a temporary JWT secret at each start, so a
previous session requires sign-in again. This offline rehearsal does not require
a `.env` file and disables external AI.

For AI tutoring, configure backend-only Groq settings privately as described in
[AI integration](ai_integration.md), then omit `-DisableAI`. Never commit `.env`,
provider keys, student databases, `.venv`, or `node_modules`.

See [rehearsal startup](rehearsal_startup.md) for validation and resource-loading
details. Curriculum results appear in Analytics history; the research pre/post
summary separately requires experiment-tagged attempts.
