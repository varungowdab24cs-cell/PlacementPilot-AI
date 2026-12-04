# Explicit rehearsal startup

From the project root, choose an existing curated demo database explicitly:

```powershell
.\scripts\start_manual_rehearsal.ps1 -DatabasePath 'C:\absolute\demo.db' -BackendPort 18140 -FrontendPort 18740 -DisableAI
```

Preflight opens SQLite read-only, prints the resolved path and aggregate catalog
counts, and checks all subjects, topics and MCQs against the curated dataset and
its manifest. Saved student activity is allowed. Missing, changed or additional
catalog records stop startup; nothing is repaired or deleted. Refreshing catalog
content is not a startup operation. Keep the terminal open; press Enter to stop
the services started by the launcher. Occupied ports are rejected.

Creation and additive resource loading are separate, explicit operations:

```powershell
.\.venv\Scripts\python.exe -m scripts.create_demo_database --destination 'C:\absolute\NEW-demo.db'
.\.venv\Scripts\python.exe -m scripts.validate_demo_database --database 'C:\absolute\NEW-demo.db'
# Optional resource maintenance on an existing database: preview before applying.
.\.venv\Scripts\python.exe -m scripts.load_coding_problems --database 'C:\absolute\demo.db' --dry-run
.\.venv\Scripts\python.exe -m scripts.load_coding_problems --database 'C:\absolute\demo.db' --apply
```

Creation refuses existing destinations. Validation never checks private student
contents or requires an empty history. It validates MCQs, not the completeness
of the optional learning-link/coding catalogs. Do not point startup at an
application database merely because it exists. Without `-DisableAI`, the existing
backend provider configuration remains in use; no keys belong in frontend settings.
