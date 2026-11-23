# Curated topic-learning links

The learning path offers optional explanations before Start/Resume practice or
Review result. Reading is not tracked and does not establish completion,
correctness, or mastery. Existing activity, attempt, scoring, and recovery rules
are unchanged. Links use current topic mappings, not historical snapshots.

## Storage and curation

`data/resources/topic_learning_links.json` contains twelve original descriptions
and explicit subject/topic names. IDs from other databases are never reused.
Rows use the existing Resource table with `resource_type=learning_link`, separate
from `external_problem`. Two nullable metadata columns, `provider` and
`verified_on` (ISO date), preserve existing rows. Application initialization uses
the existing additive-column convention. It does not load any curated rows.
The opt-in loader can add just these columns to a pre-feature resource table.
Unrelated tables and records are not changed.

All pages below were opened and their relevant explanatory content reviewed on
**2026-11-23**. This establishes point-in-time availability and relevance, not
permanent availability, independent expert review, or research validation.
Python links are pinned to the demo's Python 3.12 assumptions. No article text is
copied into the application. Ordinary tests never request these websites.

| Subject | Topic | Title / verified destination | Provider |
|---|---|---|---|
| Python Programming | Loops | [For loops and range](https://docs.python.org/3.12/tutorial/controlflow.html#for-statements) | Python documentation |
| Python Programming | Loops | [While statement reference](https://docs.python.org/3.12/reference/compound_stmts.html#the-while-statement) | Python documentation |
| Python Programming | Functions | [Defining functions](https://docs.python.org/3.12/tutorial/controlflow.html#defining-functions) | Python documentation |
| Python Programming | Functions | [Function arguments](https://docs.python.org/3.12/tutorial/controlflow.html#more-on-defining-functions) | Python documentation |
| Data Structures | Arrays | [Array concepts and operations](https://www.geeksforgeeks.org/dsa/array-data-structure-guide/) | GeeksforGeeks |
| Data Structures | Arrays | [Typed numeric arrays in Python](https://docs.python.org/3.12/library/array.html) | Python documentation |
| Data Structures | Stacks | [Using lists as stacks](https://docs.python.org/3.12/tutorial/datastructures.html#using-lists-as-stacks) | Python documentation |
| Data Structures | Stacks | [Deque operations](https://docs.python.org/3.12/library/collections.html#collections.deque) | Python documentation |
| Quantitative Aptitude | Percentages | [Percent basics](https://www.mathsisfun.com/percentage.html) | Math is Fun |
| Quantitative Aptitude | Percentages | [Percentage change](https://www.mathsisfun.com/numbers/percentage-change.html) | Math is Fun |
| Quantitative Aptitude | Ratios | [Ratio basics](https://www.mathsisfun.com/numbers/ratio.html) | Math is Fun |
| Quantitative Aptitude | Ratios | [Proportions](https://www.mathsisfun.com/algebra/proportions.html) | Math is Fun |

## Read API

`GET /topics/{topic_id}/resources` requires the existing student Bearer JWT.
It returns 200 with a list (including `[]` when no learning links exist), 401
for missing/expired authentication, 404 for an unknown topic, 422 for malformed
IDs, and 409 for invalid persisted learning metadata. The response allows only
`id`, `subject_id`, `subject_name`, `topic_id`, `topic_name`, `title`, `provider`,
`url`, `resource_type`, `description`, and nullable `verified_on`.

Only absolute HTTP(S) destinations without credentials, whitespace, or backslash
ambiguities are accepted. Invalid destinations are rejected rather than rendered.
The server never fetches a student-supplied URL. No resource-write API is added.
DSA filtering/statistics still select only external coding problems. Learning
resources are excluded from adaptive activity-title selection so they cannot
silently replace MCQ recommendations with unsupported resource activities.

The frontend fetches once per distinct topic per render, validates response
mapping and URLs, and uses native new-tab link buttons. Empty resources,
unavailable backend/invalid metadata, and expired authentication have distinct
handling. There is no cross-user cache. Existing practice controls remain usable
after a resource-loading error; expiration follows centralized sign-in recovery.

## Explicit setup (PowerShell from project root)

Fresh setup includes the links in the same transaction as the curated MCQs:

```powershell
.\.venv\Scripts\python.exe -m scripts.create_demo_database --destination 'C:\Users\varun gowda\Desktop\PlacementPilot-AI\placementpilot-learning-links-rehearsal-20261123.db'
```

Choose a new filename if this one exists. The existing creator refuses any
existing destination, configured application database, or root application DB.
See [demo_setup.md](demo_setup.md) for terminal-local backend/frontend startup,
registration, and known question filters. Set DATABASE_URL to the same absolute
new path; keep AI disabled. Do not accidentally start against the old database.

For an existing catalog, inspect a preview first. These commands are **opt-in**;
they are never run by startup and were not applied to any pre-existing user DB:

```powershell
.\.venv\Scripts\python.exe -m scripts.load_learning_resources --database 'C:\absolute\catalog.db' --dry-run
.\.venv\Scripts\python.exe -m scripts.load_learning_resources --database 'C:\absolute\catalog.db' --apply
```

Without `--apply`, preview is the default and opens SQLite read-only. Paths must
be absolute and already exist. The loader never initializes an application
engine, reads .env, or creates missing databases/topics. Preview reports insert,
unchanged, and missing-column counts. Apply takes a SQLite write reservation,
validates all mappings/conflicts, adds nullable columns if needed, and inserts in
one transaction. Exact repeats are unchanged; a colliding URL/title with different
metadata or topic mapping aborts the whole operation. It does not overwrite or
refresh existing records, even when the verification date changes. Resolve such
conflicts explicitly outside this loader. Keep backups under normal operational
procedures before electing to change an existing database.

## Manual rehearsal

On a newly created database, register/sign in, submit a benchmark, and open My
Learning Path. Each recommended demo topic should show two matching learning
links, title/provider/description, and its unchanged Start/Resume/Review action.
Open an explanation: it should open a new tab and leave path completion unchanged.
Start practice, leave, and resume the same attempt; resource reads alone must not
create answers or adaptive evidence. Websites may change or become inaccessible;
no fallback links or reading-tracking claims are made.
