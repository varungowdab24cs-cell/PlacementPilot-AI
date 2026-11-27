# Executable MCQ path activities

Complete a benchmark, open My Learning Path, and choose Start practice on an
available MCQ item. The backend selects up to four questions matching the exact
topic and recommended difficulty. One matching question is sufficient; fewer
than four are disclosed, zero disables launch. Resources and other activity
types are explicitly unavailable through this MCQ workflow.

`POST /adaptive/learning-path/items/{item_id}/start` requires the owner token.
It creates or resumes one linked assessment per item and returns the existing
safe assessment-start schema. Opening does not complete anything. Another
student receives 404; unsupported, completed, unavailable or superseded items
receive 409. GET learning-path returns availability without generating paths.

Answer every question, then submit through the existing assessment endpoint.
Completion means finishing the practice, including a score of zero; it does not
mean mastery. An incomplete answer set receives 422. The submission transaction
validates the linked item's ownership, active path, topic, difficulty and MCQ
type before completing it. A path superseded during practice cannot be completed
by that attempt: 409 leaves it incomplete. Open the latest path instead.
After a definitive practice rejection, the recovery panel offers an explicit
exit that leaves the server attempt incomplete. Ambiguous failures retain the
original payload and do not offer that rejection-only action.

Scored answers count once through assessment accuracy/consistency. The single
`mcq_assessment` PracticeRecord is a completion audit record, excluded from the
practice-completion mastery component to avoid counting the same work twice.
Existing mastery weights and evidence thresholds are unchanged.

Answers, completion, practice record and adaptive refresh commit together.
SQLite write serialization protects starts and submissions across connections;
identical submissions return the saved result without extra records. Generic
practice flags cannot complete MCQ path items. Ordinary standalone self-reported
practice retains its existing behavior.

Practice recalculation refreshes recommendations but preserves the current
active path and its completed-item progress. A later benchmark or explicit
recalculation may supersede it. Pending activities are revalidated at launch
and submission; the page does not generate replacement paths on reads.

The new `path_practice_attempts` table is additive and created by existing
metadata initialization; no existing columns or historical records are changed.
No historical inconsistencies are repaired. Timing and current-catalog review
limitations described in assessment_recovery.md still apply.

Manual demo: use the separate demo database setup, register a fresh student,
complete a Loops benchmark, open My Learning Path, start the medium Loops item,
answer every question and submit. Read the score separately from completion.
Use Open My Learning Path to see persisted progress; reload to confirm it stays.
Try leaving a question unanswered to observe validation, or disconnect during
submission to exercise the existing saved-result/retry controls. At least two
topic assessment attempts are required for classified mastery. This is not
evidence of learning effectiveness. Local resources, DSA completion and RAG are
not integrated.

## Discovering and resuming unfinished practice

Learning-path items add `practice_state` (`not_started`, `in_progress`, or
`completed`), `attempt_id`, and `result_attempt_id`. These are derived from the
owned `PathPracticeAttempt` and attempt completion record. No link means no MCQ
attempt; a historical completed activity without a link has no fabricated result.
Path reads never launch attempts, recalculate mastery, or replace paths.

`GET /assessments/attempts/{attempt_id}` is an authenticated, owner-only read of
identifiers, start/completion timestamps, `status`, `learning_path_item_id`, and
safe questions in question-ID order. It returns no correct answers or
explanations, including for completed attempts. Foreign and missing attempts
return 404, unauthenticated requests 401. Incomplete practice on a superseded
path, with missing questions, or mismatched topic/difficulty/type returns 409.
Completed attempts expose `result_attempt_id`; use the existing owner-only
`GET /assessments/attempts/{attempt_id}/result` for review. Completed historical
results can still be reviewed after their path is superseded.

Unfinished items appear first with Resume practice. Resume reads the same saved
attempt, never starts another. Within a valid frontend session, the active
answer map and question position are preserved, scoped by authenticated session
and attempt ID. A different active draft requires an explicit discard checkbox.
A different attempt cannot replace an immutable pending submission; the same
attempt returns to Check saved result / Retry same submission without changing
the captured payload. Logout, expiry and student changes clear private state.

After reload/reauthentication, Resume retrieves the same persisted attempt but
starts with no selections: unsaved drafts are not stored in the database or
browser storage. Repeated/concurrent Start requests still reuse the unique
linked attempt under SQLite write serialization. Resume reads create no answers,
practice records, completion, mastery history or recommendations.

Content remains the current catalog and current assessment membership, not a
snapshot. No alternate question set is selected on resume. Empty or mismatched
content is rejected. Historical partial deletions cannot be reconstructed or
fully detected because the original membership/count was not snapshotted;
remaining associated questions reflect current catalog state. No historical
inconsistencies are automatically repaired.

### No current recommended focus

When recalculation produces no recommendation candidates, active paths are
marked `superseded` in the same transaction as the evidence update. No empty
replacement path is created. This also applies to practice recalculation, which
otherwise retains the active path. Repeating empty recalculation creates no paths.
Later benchmark evidence can generate a new active path through the normal policy.

Historical items, practice records and results are retained. Unfinished practice
on a superseded path follows the existing 409 rules for start, resume and submit;
completed results and identical completed-submission retries remain available.
Reads never retire or repair historical paths.

`GET /adaptive/learning-path` retains its 404 contract when no active path exists.
For a student with completed evidence, a superseded path and no current saved
recommendations, its detail is: "No current recommended focus. Saved results
remain available; this does not establish proficiency across all topics."
React recognizes only this exact sanitized detail as the empty-focus state;
other missing-path, failure and authentication states remain distinct. Streamlit
already displays the backend detail and its benchmark navigation for this state.
Neither this state nor an empty recommendation list asserts that every catalog
topic has been assessed or mastered. The dashboard distinguishes first use,
insufficient classification evidence, and no current recommended focus.

Manual check on a NEW disposable database: register a synthetic student, finish
a benchmark, start an available path MCQ activity, select answers and navigate
to question 2. Leave for Learning Path, use Resume practice, and confirm the
same attempt, selections and position. Reload, sign in, and resume again: the
same attempt returns with an unsaved-selection notice and empty choices. Finish
practice, then use Review result. Try opening another item with an active draft
and verify explicit discard; with uncertain submission, use recovery instead.
