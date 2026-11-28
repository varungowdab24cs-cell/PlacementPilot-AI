# Personalized external coding practice

This is a bounded, rule-based initial policy, not validated research efficacy.
The app links to official problem pages; it does not judge code, synchronize
accounts, verify platform outcomes, or claim learning effectiveness.

## Verified gaps and policy

Previously only LeetCode/Codeforces were accepted. Recommendations ranked topic
scores without choosing a difficulty, and the Streamlit page requested numeric
IDs and returned before history when recommendations were empty. Fresh demos
contained learning links and MCQs but no coding catalog. CodeChef is now an
additional supported platform; existing Codeforces records and statistics remain.

### Codeforces historical compatibility

New discovery and outcome reporting support LeetCode and CodeChef only.
`GET /dsa/problems` and `GET /dsa/problems/recommendations` exclude Codeforces,
including All-platform and topic/difficulty-filtered reads. An explicit
`platform=codeforces` query returns 422 through normal platform validation;
there is no substitution. Authenticated outcome POSTs for a legacy Codeforces
resource return 422 with a sanitized retirement message before any writes or
adaptive work. Authentication and F2 transaction handling are unchanged.

No resources or practice records are deleted or rewritten. Owner-filtered
history/statistics still include saved Codeforces records and their evidence.
The existing public `GET /dsa/problems/{resource_id}` metadata read still accepts
legacy Codeforces IDs and exposes only public catalog metadata, not student
records. Compatibility response types retain Codeforces for that purpose.
Both frontends omit legacy entries from discovery/forms while retaining history;
React resolves historical titles/platforms through the direct metadata read.

The following policy uses existing configured thresholds and sufficiency flags.
Default minimum evidence is two completed topic assessments. No mastery formula,
weight, threshold, accuracy denominator, or completion definition is changed.

| Persisted topic evidence / classification | Default score range | Automatic difficulty |
|---|---|---|
| Insufficient data or no classified record | Not a zero score | Easy starting discovery, not diagnosed weakness |
| Weak | Below 40 | Easy reinforcement |
| Developing | 40 to below 60 | Medium |
| Good | 60 to below 80 | Medium consolidation |
| Strong | 80 and above | Hard where available |

Custom configured thresholds are respected. Within unsolved or solved groups,
Weak topics rank before Developing, then insufficient-evidence discovery, Good,
and Strong. Within a class, lower scores rank first, followed by existing target
company-category matches and resource ID for deterministic ties. Catalog entries
without a classified score do not fabricate student evidence.

Explicit difficulty filters override automatic selection, and never fall back.
Platform and topic filters always constrain the candidate set. Automatic selection
uses the nearest available normalized difficulty within that same filtered topic;
ties prefer the easier level. The response and UI disclose the preferred level,
actual level, and coverage-fallback reason. Topics without any eligible content
produce no recommendation, rather than substitute another topic.

React disables platform/topic/difficulty choices with no matching loaded catalog
content. Changing platform or topic resets an incompatible topic/difficulty to
All topics/Automatic with a visible explanation; supported explicit difficulties
still reach the backend unchanged. These controls do not change backend ranking
or automatic-difficulty policy. Streamlit retains its existing filter behavior.
Both frontends show "Read the full problem statement on CodeChef" beside
provisional listings, with the historical statement-review limitation in
expandable details. Reading/filtering/opening links records no practice outcome.

A problem with any persisted solved outcome for this student is treated as
previously self-reported solved, even if a later outcome differs. Unsolved eligible
matches rank first globally; solved matches follow as clearly labelled review
items (including when all eligible matches are solved). All outcomes remain
unverified. Outcome counts still count records, not unique solved problems.
Opening links and recommendation reads do not create practice or mastery records.
The outcome endpoint owns one transaction: it flushes the new record, runs
adaptive recalculation with `commit=False`, validates the response, then commits
once. Failures before successful commit roll back the outcome and adaptive
changes together, including retirement of an empty-focus path. Existing history
is not repaired. Outcome meanings and optional self-reported times are unchanged.

No automatic retry is made after an ambiguous failure. The endpoint remains
non-idempotent: a successful commit followed by a lost response can still leave
delivery uncertain. Refresh history without resending; a similar history entry
does not prove which request succeeded. Unexpected server failures return a
sanitized 503 without promising that a client-visible failure proves rollback.

External coding problems and learning links are both excluded from MCQ path
activity-title selection. Loading either catalog cannot turn an MCQ recommendation
into an unsupported resource activity. Existing eligible practice evidence still
participates in the unchanged mastery formula.

## Curated catalog and verification

Fourteen distinct records use stable dataset IDs and explicit subject/topic names,
not numeric IDs. LeetCode labels below were checked on the official statement.
CodeChef normalized labels are editorial estimates, not CodeChef ratings or
claims of equivalence with LeetCode. No CodeChef rating is asserted. Descriptions
are original short metadata; full statements are not copied.

On 2026-11-25, the original twelve official URLs were opened. Six LeetCode pages exposed
title, difficulty, and statement content and were reviewed for the mapped topic.
CodeChef pages exposed titles but only a JavaScript-required shell; its public
metadata API returned HTTP 403. Their statement availability and topic mapping
remain provisional pending a manual JavaScript-browser review. The UI displays
this limitation. Point-in-time checks do not guarantee permanent availability or
that submissions/judging are accessible without an external account.

| Platform | Subject / topic | Title / official URL | Normalized difficulty / provenance | Checked date / status |
|---|---|---|---|---|
| leetcode | Data Structures / Arrays | [Running Sum of 1d Array](https://leetcode.com/problems/running-sum-of-1d-array/) | easy / Easy platform label | 2026-11-25 / Content and title verified |
| leetcode | Data Structures / Arrays | [Two Sum](https://leetcode.com/problems/two-sum/) | easy / Easy platform label | 2026-11-25 / Content and title verified |
| leetcode | Data Structures / Arrays | [Maximum Subarray](https://leetcode.com/problems/maximum-subarray/) | medium / Medium platform label | 2026-11-25 / Content and title verified |
| leetcode | Data Structures / Arrays | [Product of Array Except Self](https://leetcode.com/problems/product-of-array-except-self/) | medium / Medium platform label | 2026-11-25 / Content and title verified |
| leetcode | Data Structures / Stacks | [Valid Parentheses](https://leetcode.com/problems/valid-parentheses/) | easy / Easy platform label | 2026-11-25 / Content and title verified |
| leetcode | Data Structures / Stacks | [Daily Temperatures](https://leetcode.com/problems/daily-temperatures/) | medium / Medium platform label | 2026-11-25 / Content and title verified |
| codechef | Python Programming / Loops | [Sum of Digits](https://www.codechef.com/problems/FLOW006) | easy / editorial; platform rating unknown | 2026-11-25 / Title only; statement unverified (JS required) |
| codechef | Python Programming / Loops | [Reverse The Number](https://www.codechef.com/problems/FLOW007) | easy / editorial; platform rating unknown | 2026-11-25 / Title only; statement unverified (JS required) |
| codechef | Python Programming / Loops | [Small factorials](https://www.codechef.com/problems/FCTRL2) | easy / editorial; platform rating unknown | 2026-11-25 / Title only; statement unverified (JS required) |
| codechef | Python Programming / Loops | [Chef and Notebooks](https://www.codechef.com/problems/CNOTE) | easy / editorial; platform rating unknown | 2026-11-25 / Title only; statement unverified (JS required) |
| codechef | Data Structures / Stacks | [Compilers and Parsers](https://www.codechef.com/problems/COMPILER) | medium / editorial; platform rating unknown | 2026-11-25 / Title only; statement unverified (JS required) |
| codechef | Data Structures / Arrays | [Chef and Rainbow Array](https://www.codechef.com/problems/RAINBOWA) | medium / editorial; platform rating unknown | 2026-11-25 / Title only; statement unverified (JS required) |
| leetcode | Data Structures / Arrays | [Trapping Rain Water](https://leetcode.com/problems/trapping-rain-water/) | hard / Hard platform label | 2026-11-27 / Content verified (historical dataset record) |
| leetcode | Data Structures / Stacks | [Largest Rectangle in Histogram](https://leetcode.com/problems/largest-rectangle-in-histogram/) | hard / Hard platform label | 2026-11-27 / Content verified (historical dataset record) |

This catalog covers Loops, Arrays, and Stacks only. It intentionally does not force
unrelated coding problems into Functions, Percentages, or Ratios. LeetCode Hard
coverage is available for Arrays and Stacks. Other missing automatic difficulties
still use the existing disclosed fallback; explicit filters remain strict.
Loops currently has only CodeChef easy coverage; other gaps remain honest empty
states or disclosed automatic difficulty fallbacks.

## Contracts and storage

Existing list contracts remain lists. `GET /dsa/problems`, its detail route, and
recommendations now include subject ID/name, nullable stable dataset ID, difficulty
source, nullable platform difficulty, verification date/status, and recommendation
fields. Legacy records have `legacy_unspecified` provenance and null verification
metadata rather than invented facts. Recommendations additionally populate
`recommendation_reason`, `preferred_difficulty`, `coverage_fallback`, and
`self_reported_solved`. Catalog/detail reads leave those recommendation fields
empty/default. Unknown platform or difficulty values return 422 rather than being
silently ignored. Codeforces remains accepted; no stored records are rewritten.

`GET /dsa/problems/recommendations` still requires the student's Bearer JWT;
missing/expired authentication returns 401. Catalog/detail GETs remain public.
The existing authenticated outcome POST, history GET, and statistics GET remain
in place. No catalog-write API is added or weakened.

One nullable `resources.coding_metadata` JSON column stores dataset identifier,
difficulty provenance/platform label, and verification status. Existing provider
and verification-date columns are reused. Startup only adds the nullable column
through the existing migration convention; it never loads this dataset. Existing
records keep null metadata. Upgrade/loader preservation is tested only against
disposable fixtures, not user databases.

The page obtains topic choices from the coding catalog with subject-qualified
names, shows reasons and direct new-tab links, and preserves history with zero
recommendations. Empty catalog, restrictive filters, insufficient evidence,
backend errors, and session expiry have distinct states. Authentication expiry
and logout use existing centralized cleanup. Outcome forms send once per explicit
submit and never send merely because a link opens or a page reruns.

## Safe setup and start (PowerShell from project root)

Fresh demo creation includes 72 MCQs, 12 learning links, and 14 coding problems in
one explicit transaction, without synthetic history. Choose a NEW absolute file:

```powershell
.\.venv\Scripts\python.exe -m scripts.create_demo_database --destination 'C:\Users\varun gowda\Desktop\PlacementPilot-AI\placementpilot-coding-rehearsal-20261125.db'
```

For an existing database, preview first; applying is explicit and never automatic:

```powershell
.\.venv\Scripts\python.exe -m scripts.load_coding_problems --database 'C:\absolute\catalog.db' --dry-run
.\.venv\Scripts\python.exe -m scripts.load_coding_problems --database 'C:\absolute\catalog.db' --apply
```

Paths must be absolute existing SQLite files for loading. Preview opens read-only;
apply uses BEGIN IMMEDIATE and plans all mappings/conflicts before nullable schema
additions/inserts, then commits once. Exact repeats are unchanged. Colliding URLs
or platform/title records with different metadata/mappings abort without overwrite.
Missing/ambiguous subjects/topics abort; none are automatically created. This
strict policy may reject a legacy Two Sum record with unknown metadata: resolve
conflicts deliberately outside the loader rather than silently replacing it.
The legacy `seed_external_problems` script is not the safe curated loader and was
not run. No loader or migration was applied to pre-existing user databases.

Start the new backend only, with terminal-local variables and disabled AI:

```powershell
$env:DATABASE_URL = 'sqlite:///C:/Users/varun gowda/Desktop/PlacementPilot-AI/placementpilot-coding-rehearsal-20261125.db'
$env:JWT_SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
$env:CATALOG_ADMIN_API_KEY = ''
$env:GROQ_API_KEY = ''
$env:GROQ_MODEL = ''
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 18080
```

In another project-root PowerShell terminal:

```powershell
$env:BACKEND_URL = 'http://127.0.0.1:18080'
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 18580 --server.headless true --browser.gatherUsageStats false
```

Check ports first; do not stop unrelated services. These variables do not edit
.env or the persistent environment. See demo_setup.md for registration and the
benchmark/MCQ practice journey. Do not seed fabricated mastery/history.

## Manual checks when browser integration is unavailable

Register/sign in as a new synthetic student on the new DB, open DSA practice,
and confirm easy starting recommendations and named topic filters. Select
CodeChef, then LeetCode, and verify platforms remain strict. In React, select
LeetCode / Arrays / Hard, then switch to CodeChef: the unavailable Hard choice
is disabled and its reset to Automatic is explained. In Streamlit, an explicit
Hard filter without matching content still gives an honest empty state. Practice
history remains visible. Expand a CodeChef listing to inspect its verification
qualification. Open a problem and
return; statistics should not change. Save one explicit self-reported outcome,
refresh history, and check its unverified label. Revisit after genuine assessments
to inspect the corresponding evidence-based policy reason. Review CodeChef
statements in a normal JavaScript-capable browser before treating those mappings
as content-verified. Automated fixtures/AppTest do not establish browser quality
or third-party judging availability.

## Current snapshot clarification — 2026-11-28

The curated catalog contains fourteen coding problems, including Trapping Rain
Water (Arrays / Hard) and Largest Rectangle in Histogram (Stacks / Hard).
Their dataset verification date is 2026-11-27; this packaging pass did not recheck
external sites. Verification is point-in-time, not a permanent availability guarantee.
For an earlier twelve-problem catalog, use the explicit preview/apply loader above:
two records are added when existing metadata matches. Existing records and student
history are preserved; conflicts abort without overwriting records.
The manual rehearsal launchers are untracked, working-copy-only helpers and may apply a
loader to an existing database or enable configured AI. Prefer the committed
commands in [current setup](current_setup.md), which also documents accepted
CodeChef presentation differences and partial browser-verification limits.
