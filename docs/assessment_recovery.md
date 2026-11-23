# Assessment submission and result recovery

`POST /assessments/{attempt_id}/submit` requires the attempt owner's bearer
token. Its body remains `{answers: [{question_id, selected_answer,
time_taken_seconds?}]}`. Timing is optional and defaults to an unavailable 0
placeholder; explicit legacy values remain accepted. See [metric interpretation](student_metrics.md).
Scoring remains deterministic Python logic.

The submission route owns one transaction for answers, score, completion,
mastery, mastery history, recommendations, and learning-path writes. It flushes
the submission before collecting adaptive evidence. The shared mastery service
accepts `commit=False` for this transaction; its default remains `commit=True`
for existing practice and explicit-recalculation callers.

After ending the authentication-only read transaction, submission's first
database operation is an owner-filtered no-op UPDATE. This acquires SQLite's
write reservation before reading completion state. Concurrent writers wait on
the database lock, including across processes; no process-local lock is used.
The existing SQLite timeout bounds that wait. Lock failures and unexpected
submission/adaptive errors return sanitized HTTP 503. Transaction failure rolls
back submission and adaptive writes together.

## Response and retry contract

| Operation/state | Status | Behavior |
|---|---|---|
| First successful submission | 200 | Returns persisted scoring and answer/topic review |
| Identical completed retry | 200 | Returns existing result; no regrading or adaptive recalculation |
| Different completed payload | 409 | Cannot overwrite the completed attempt |
| Unknown question in an incomplete attempt | 422 | No submission writes persist |
| Missing or invalid credentials | 401 | Authentication required |
| Missing attempt or another student's attempt | 404 | Does not disclose ownership |
| Unexpected submission failure or lock timeout | 503 | Check saved result, then retry if incomplete |

Retry comparison uses question IDs, trimmed/case-folded answer text (the same
normalization as scoring), and integer timing values from persisted answers.
JSON list order is irrelevant. Timing changes, omitted answers, and additional
answers are conflicts. Empty submissions are also idempotent. The originally
persisted answer text and completion timestamp are returned on a retry.

`GET /assessments/attempts/{attempt_id}/result` is an authenticated, owner-only
read. It returns the same `AssessmentResult` structure with HTTP 200 only after
completion. Incomplete attempts return 409 without answer keys or explanations;
missing/foreign attempts return 404. A legacy completed attempt with no saved
score returns an actionable 409 rather than fabricating a score.

## Frontend recovery

The API client sends the submission once. A connection error, server error, or
unreadable response triggers one GET for the owned saved result, never an
automatic second POST. If recovery is unavailable, the assessment page retains
the original answer/timing payload in session state and offers **Check saved
result** and **Retry same submission**. Editing is suspended while confirmation
is pending, keeping an explicit retry identical. Session-expiry errors retain
the existing sign-in behavior. No recovery action starts another attempt.

## Existing data and limits

Completed results include one `answers` review entry for every assessed question,
including unanswered questions. Each entry contains `question_id`, `prompt`,
`options`, `selected_answer`, `correct_answer`, `explanation`, `is_correct`, and
`time_taken_seconds`. Unanswered entries use `selected_answer: null`,
`time_taken_seconds: null`, and `is_correct: false`; no answer record or timing
measurement is invented. `answered_questions` still counts submitted answers,
and scoring still uses all assessment questions. First submission, identical
retry, and result GET use the same response builder and schema.

The question prompt, options, correct answer and explanation come from the
current catalog. They are not immutable historical evidence. Student question
reads and attempt-start responses continue to exclude keys and explanations.

The UI displays catalog strings literally in wrapped preformatted blocks,
preserving multiline/code content without interpreting HTML or Markdown. Radio
choices use internal positions and a null unanswered sentinel. Widget keys are
scoped to the attempt and question, and the independent answer map restores
selections after navigation. Pending recovery bypasses answer editing and retains
the original submission payload. The existing payload still repeats total
assessment elapsed time for answered questions; it is not measured per-question
solving time. This task does not redesign timing analytics.

This change does not repair historical completed attempts whose adaptive work
was omitted by an earlier partial commit. Retrieval and identical retries do
not create missing mastery/path records. No migration or backfill is performed.
Review keys, explanations, topic membership, and total question counts still
come from the current catalog; this task does not add immutable question
snapshots. Browser session loss clears the retained frontend payload, but an
owner with the attempt ID can retrieve completed results through the API.

SQLite serializes writers database-wide. A request exceeding its lock timeout
may need an explicit retry. Other practice/recalculation operations retain
their existing transaction behavior; this repair does not make those workflows
atomic.
