# Student metric interpretation

The browser no longer submits whole-assessment elapsed seconds for every answer.
The interaction-updated assessment timer is a pacing aid only. There is no new
attempt-duration or per-question measurement. Existing answer timing integers
have no provenance marker and cannot be repaired or treated as measured solving
time. Historical records remain unchanged.

`SubmittedAnswer.time_taken_seconds` still accepts integers 0–86400 for existing
API clients. It may now be omitted: the stored default 0 is an unavailable
compatibility placeholder, not a measurement. Result responses retain raw timing
values for compatibility, not analytics. Student analytics retain the
`average_time_taken_seconds` key but always return null, including for legacy
nonzero values. No timing aggregate is relabeled as assessment duration.

Retained submission payloads are unchanged after capture. Omitted timing
normalizes to 0; identical retries compare that same value. Previously retained
payloads containing explicit timing still work, and conflicting timing still
receives 409. No scoring, mastery weights, thresholds, or transaction logic change.

The authenticated `/adaptive/mastery` response adds descriptive fields:

- `observed_accuracy`: 100 × `correct_answers` / `assessed_questions`, rounded to
  two decimals; null with no assessed questions. The denominator includes all
  questions in each completed owned attempt, including unanswered questions.
- `completed_attempts`: completed owned attempts. MCQ path practice contributes
  through its attempt once, not again through its practice record.
- `assessed_topics`: distinct topics appearing in those completed attempts.
- `available_topics`: current catalog topics containing at least one MCQ.
- `completed_mcq_activities`: persisted completed MCQ path practice records;
  finishing practice does not establish correctness or mastery.

Existing `overall_score` remains the unweighted mean of estimated mastery scores
for `classified_topics` only. Classification requires the configured minimum
assessment evidence (default two topic attempts). Unclassified scores are null,
not zero. `total_topics` retains its old meaning (mastery profile rows), and is
not used as the number of assessed topics. For example, two 75% topic attempts
with consistency 100 and no non-MCQ practice produce estimated mastery 81.25
under the unchanged available-component weighting. This is neither 81.25%
accuracy nor mastery of unassessed topics.

Topic accuracy retains its existing mean of topic-attempt percentages; overall
observed accuracy is question-weighted. Different attempt lengths can make these
different. The existing topic practice-completion component excludes MCQ path
records to avoid counting the same evidence twice. DSA self-reported solving
times remain separate from assessment timing. Repeated scores or estimate
changes do not prove learning improvement or research effectiveness.

Questions/options and assessment membership still use current catalog content,
not immutable historical snapshots. Catalog edits/deletions and historical
inconsistent attempts can limit interpretation; no historical records are
automatically repaired. These are descriptive application metrics.
