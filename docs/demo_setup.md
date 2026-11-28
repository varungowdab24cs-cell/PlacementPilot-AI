# Reproducible demonstration (dataset v1)

The original server-side dataset is `scripts/demo_dataset.py`: Python Programming
(Loops, Functions), Data Structures (Arrays, Stacks), and Quantitative Aptitude
(Percentages, Ratios). Each topic has four easy, four medium and four hard MCQs.
All Python questions assume Python 3.12. Numeric answers are exact unless the
prompt explicitly requests rounding. Difficulties are editorial estimates,
not empirically validated levels. This is demonstration material, not a research
instrument or an independently expert-reviewed bank.

Run from the project root in separate PowerShell terminals. Use a NEW filename
if the destination already exists. Creation never removes or overwrites files.
Failed creation can leave a reserved file; inspect it and choose another name.

For current React/Streamlit startup and an offline wrapper that overrides `.env`
reliably across PowerShell versions, see [current setup](current_setup.md).
All ports below are configurable examples. Creation writes a NEW database;
additive loaders are a separate opt-in operation, not a reset.

## 1. Create the separate database

```powershell
$demoDb = Join-Path ([System.IO.Path]::GetTempPath()) ('placementpilot-demo-' + [guid]::NewGuid().ToString('N') + '.db')
.\.venv\Scripts\python.exe -m scripts.create_demo_database --destination $demoDb
if ($LASTEXITCODE -ne 0) { throw 'Demo creation failed.' }
```

The destination must be absolute, its parent must exist, and neither the
configured application database nor the root application database is permitted.
The creator reserves the path exclusively before importing domain models. It
uses its own engine rather than application startup/migrations. Schema, catalog
and stable-ID manifest creation share one explicit transaction. No students,
attempts, mastery or practice history are seeded. Generated `.db` files are
ignored by Git. Do not serve the answer-bearing Python dataset as static files.

## 2. Start the backend against that database

These variables affect this terminal and its children only. Closing it discards
them; no real `.env` or persistent user environment is changed. A fresh JWT
secret invalidates prior sessions. Catalog writes and AI are disabled here.

```powershell
$env:DATABASE_URL = 'sqlite:///' + $demoDb.Replace('\', '/')
$env:JWT_SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
$env:CATALOG_ADMIN_API_KEY = ''
$env:GROQ_API_KEY = ''
$env:GROQ_MODEL = ''
$env:DEBUG = 'false'
.\.venv\Scripts\python.exe -c "import os,uvicorn; os.environ.update(GROQ_API_KEY='',GROQ_MODEL='',CATALOG_ADMIN_API_KEY='',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1'); uvicorn.run('backend.app.main:app',host='127.0.0.1',port=8010)"
```

## 3. Start Streamlit in a second terminal

```powershell
$env:BACKEND_URL = 'http://127.0.0.1:8010'
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.port 8510
```

Open `http://127.0.0.1:8510`, choose **Create account**, register a fresh student
with credentials you choose privately, then sign in. Save goals through the
normal profile flow. Do not reuse actual student data for a demonstration.

## 4. Known filters and sequence

Select **Python Programming / Loops / easy**, which has four questions. Select
all four in the assessment count and submit actual answers. Review the full
questions, answer keys and explanations only after completion. Visit the
learning-path page, then complete another actual Loops assessment (medium also
has four questions). The default minimum evidence is two completed topic
assessment attempts before classified mastery. One attempt still provides
accuracy and insufficient-data recommendations; it does not establish mastery.

Every listed topic supports easy/medium/hard filters with four questions each;
**All** difficulty has twelve per topic. Selection remains the existing first-N
workflow, not randomized or balanced research testing. Repeating an assessment
can introduce memory effects. Do not claim measured learning effectiveness.

## Local study notes and resource limits

Use the following local content alongside the demo. It maps exactly to catalog
names and contains no invented or externally verified URLs:

| Subject / topic | Local study focus |
|---|---|
| Python Programming / Loops | Trace range endpoints and each loop state. Distinguish break, continue and normal loop exhaustion; use a copy when removing list elements during traversal. |
| Python Programming / Functions | Trace local bindings, mutable arguments and defaults, recursion base cases, closures and generator termination. |
| Data Structures / Arrays | Draw zero-based indices; derive prefix sums, rotations and contiguous segments; distinguish strict comparison from equality. |
| Data Structures / Stacks | Draw bottom-to-top state after every operation; match bracket types; evaluate postfix operands in the correct order; track duplicate minima. |
| Quantitative Aptitude / Percentages | Identify the denominator, apply successive multipliers, and solve mixture changes using conserved non-water volume. |
| Quantitative Aptitude / Ratios | Reduce ratios, equalize shared terms, convert total parts to quantities and invert time ratios to obtain rates. |

New demo creation also loads twelve curated external learning links (two per
topic) from `data/resources/topic_learning_links.json`, plus fourteen coding problems
(eight LeetCode and six CodeChef) from `data/resources/curated_coding_problems.json`,
including LeetCode Hard coverage for Arrays and Stacks. Learning Path shows the learning links
beside MCQ activities; opening a link records no completion or mastery evidence.
The `learning_link` resource type is excluded from adaptive activity selection,
so these links do not replace executable MCQ practice. See
[topic_learning_links.md](topic_learning_links.md) for verification dates, safe
loading into an existing catalog, API behavior, and rehearsal steps. Local notes
remain documentation only. For coding-platform coverage, difficulty provenance, verification limitations,
and explicit loading commands, see [external_coding_practice.md](external_coding_practice.md).
AI remains separately configured.

Stable dataset IDs are persisted in `demo_dataset_manifest`, a server-side
mapping to question IDs, and are not added to student responses.
