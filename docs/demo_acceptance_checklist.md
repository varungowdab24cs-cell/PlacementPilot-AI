# PlacementPilot AI demo acceptance checklist

This is a newly generated, project-specific 46-check checklist based on the
verified `f8fc1413696ff4304848754cfff7201ac66c6ef2` checkout, the handover,
the setup/feature documentation, and the rehearsal evidence recorded in
`demo_run_sheet.md`. It is not the missing original Sunday 46-check plan.

Use only synthetic accounts and the disposable demo database. Do not include
passwords, API keys, bearer tokens, or other credentials in evidence. A check
is **PASS** only when its stated outcome is observed; automated tests alone do
not substitute for checks that explicitly require a browser or provider run.

## Status key

- **PASS** — evidence is recorded from the current rehearsal or test run.
- **PENDING** — not yet observed or not documented well enough to claim.
- **BLOCKED** — attempted but could not be completed because of an external
  dependency or environment condition.
- **DEFERRED** — intentionally outside this demo's implemented scope.

## Checklist

### Setup, data, and safety

1. **PASS — Verified source checkout.** Confirm the demo is on `main` at
   `f8fc1413696ff4304848754cfff7201ac66c6ef2`. Evidence: baseline recorded in
   the run sheet and handover.
2. **PASS — Backend starts on loopback.** Start the API bound to `127.0.0.1`;
   `/health` returns `{"status":"ok"}`. Evidence: recorded health check.
3. **PASS — React app starts.** Open the configured local React/Vite URL and
   confirm HTTP 200. Evidence: recorded response on port 18740.
4. **PASS — Same-origin API proxy.** Confirm browser API calls use the Vite
   `/api` proxy to the configured backend. Evidence: documented and used in
   rehearsal; direct cross-origin requests are not the supported setup.
5. **PENDING — Credential hygiene.** Confirm provider credentials are only in
   backend process/environment configuration, absent from `VITE_*`, source,
   logs, screenshots, and committed files; revoke any key exposed during setup.
   Do not record the credential itself.
6. **PASS — Demo catalog counts.** Confirm 72 MCQs, 6 topics, 12 learning links,
   and 14 curated coding problems in the disposable database. Evidence:
   recorded rehearsal counts.
7. **PASS — New demo starts without student history.** Confirm database
   creation seeds no students, attempts, mastery, or practice history.
   Evidence: creator behavior and fresh database inspection.
8. **PASS — Backup/restore safety.** Verify selected backup integrity and table
   counts using a throwaway copy; do not overwrite the live demo database.
   Evidence: restore drill and SQLite integrity checks recorded.

### Accounts, authentication, and profile

9. **PASS — Registration flow.** Register a synthetic user through the React
   account form. Evidence: rehearsal registration, including the additional
   Tutor-verification account.
10. **PASS — Sign-in flow.** Sign in with a registered synthetic account and
    reach its protected dashboard. Evidence: completed in browser rehearsal.
11. **PENDING — Invalid sign-in.** Submit incorrect credentials and confirm a
    safe, actionable error appears without exposing internal details.
12. **PENDING — Protected-route redirect.** Open a protected route while signed
    out; confirm redirect to sign-in and return to the requested allowed route
    after successful sign-in.
13. **PASS — Reload/session behavior.** Reload the app and confirm the
    memory-only session requires sign-in again while backend-saved records
    remain intact. Evidence: observed during restart/recovery rehearsal.
14. **PENDING — Explicit logout.** Log out and confirm protected content is
    cleared and the app returns to sign-in.
15. **PENDING — Profile read/edit/persistence.** Read and update supported
    profile fields, reload the saved profile, and verify persisted values.
16. **PASS — Student data isolation.** Switch between the clean Student A and
    history-bearing Student B; confirm neither sees the other's student
    history. Evidence: account-isolation rehearsal.

### Dashboard and analytics

17. **PASS — Empty dashboard state.** With a newly registered student, confirm
    no-history metrics show unavailable/insufficient evidence rather than
    implying zero proficiency. Evidence: observed for the new synthetic account.
18. **PASS — Dashboard with saved history.** With Student B, confirm saved
    assessment history and current preparation data load. Evidence: browser
    rehearsal and recovery check.
19. **PASS — Metric definitions are visible.** Confirm the dashboard explains
    observed accuracy, estimated mastery, scope, and evidence limitations.
    Evidence: browser review and documented metric copy.
20. **PASS — Analytics route renders.** Open React `/analytics` and confirm
    analytics content renders for the signed-in demo account. Evidence: browser
    rehearsal.
21. **PASS — Analytics reconcile to stored records.** Compare displayed
    assessment, answer coverage, mastery, path, and coding aggregates with
    saved demo records. Evidence: metric reconciliation was performed.
22. **PENDING — Analytics empty-state review.** Open analytics with a clean
    account and verify empty/insufficient-evidence treatment is clear and
    non-misleading.

### Assessments and review

23. **PASS — Assessment catalog and filters.** Find available benchmark
    assessments and use supported subject/topic/difficulty filters. Evidence:
    browser rehearsal and completed benchmark runs.
24. **PASS — Start benchmark.** Start an available benchmark and confirm a
    student attempt is created through the normal app flow. Evidence: saved
    attempts in the demo database.
25. **PASS — Submit and grade answers.** Complete a benchmark and confirm a
    result is returned and saved. Evidence: five completed Student B
    assessments and saved answers.
26. **PASS — Review completed attempt.** Open a completed result and verify
    submitted answers, correctness, and review details are available after
    completion. Evidence: assessment/review browser rehearsal.
27. **PASS — Duplicate submission protection.** Double-submit one benchmark
    and confirm only one completed attempt is recorded. Evidence: Stacks
    double-submit rehearsal and database inspection.
28. **PASS — Lost-response recovery.** Recover a completed owned attempt using
    saved result state without creating a duplicate submission. Evidence:
    reload/sign-in recovery and backend recovery tests.

### Learning path and practice

29. **PASS — Learning path and curated resources.** Open the path and confirm
    topic-linked study resources and MCQ activities are presented. Evidence:
    Arrays and Functions path rehearsal.
30. **PASS — Start MCQ path practice.** Start a path activity and confirm it is
    saved as an activity distinct from a benchmark result. Evidence: two saved
    Student B path practices.
31. **PASS — Resume and review practice.** Resume unfinished work and review
    completed practice without losing saved answers. Evidence: browser recovery
    rehearsal.
32. **PASS — Completion is not represented as mastery.** Verify path activity
    completion is not presented as correctness or proficiency by itself.
    Evidence: UI copy and metrics reviewed.
33. **PENDING — Empty-focus recalculation.** Exercise a state where recalculation
    has no recommendation candidates and verify stale active paths are
    superseded without creating an empty replacement. Backend tests cover the
    behavior; browser acceptance remains unrecorded.

### Coding practice

34. **PASS — Curated coding catalog.** Open Coding Practice and confirm
    available curated problems and platform links load. Evidence: browser
    rehearsal and catalog counts.
35. **PASS — Coding filters/disclosures.** Exercise platform/topic/difficulty
    filters and the problem-detail disclosure copy. Evidence: browser review.
36. **PASS — Unsupported Codeforces discovery is restricted.** Confirm new
    Codeforces discovery/outcome requests are rejected as documented, while
    supported LeetCode/CodeChef catalog flows work. Evidence: backend test
    suite and documented API contract.
37. **PENDING — External problem navigation.** Open a curated external problem
    link and confirm it opens the intended platform without implying the app
    verifies external completion.
38. **PASS — Coding outcome atomicity.** Confirm submitted self-reported coding
    outcomes and required adaptive changes are committed atomically. Evidence:
    backend tests passed; no browser fault-injection check is recorded.

### AI Tutor

39. **PASS — AI-disabled fallback.** With AI intentionally disabled, send a
    Tutor draft and confirm a clear unavailable message, retained draft, and
    no saved user message. Evidence: fallback rehearsal.
40. **BLOCKED — Live Groq response.** With valid backend-only `GROQ_API_KEY`,
    `GROQ_MODEL`, network, and provider quota, send a Tutor question and confirm
    a structured answer and suggested actions are returned and saved. Evidence:
    latest browser attempt reported provider unavailable/timeout; no live reply.
41. **PENDING — Tutor mode and response structure.** Exercise concept, hint,
    aptitude, and programming modes against the live provider and verify valid
    structured replies for each. Provider-backed browser verification remains
    outstanding.
42. **PENDING — Tutor conversation privacy.** Create conversations as both
    demo students and verify one account cannot list/read the other's sessions
    or messages. Automated ownership tests exist; browser acceptance is not
    recorded.
43. **PASS — Tutor send recovery/no automatic retry.** Confirm known failures
    retain the draft and uncertain outcomes require history refresh rather
    than an automatic repeat. Evidence: fallback/recovery rehearsal and
    frontend behavior review.

### Resilience, responsive review, and release readiness

44. **PASS — Backend outage recovery.** Stop the backend during a dashboard
    visit, confirm the app shows a recoverable error, restart it, sign in again,
    and verify saved data returns. Evidence: controlled outage rehearsal.
45. **PENDING — Projector/large-display review.** Review the actual presentation
    setup for legibility, clipping, navigation, and key demo screens. This
    requires the intended projector/display and has not been performed.
46. **PENDING — Final acceptance and release decision.** Review all checklist
    evidence with the project owner, resolve or explicitly accept blocked and
    pending items, then decide whether to create the proposed demo release tag.
    No release tag should be created before that decision.

## Current tally

Based on evidence currently recorded: **33 PASS, 12 PENDING, 1 BLOCKED**.
There are no deferred numbered checks; Tech News is intentionally outside this
checklist because it has no implemented UI or API and is documented as deferred.
Reconcile this tally when check statuses are updated; do not describe the
checklist as the recovered original plan.
