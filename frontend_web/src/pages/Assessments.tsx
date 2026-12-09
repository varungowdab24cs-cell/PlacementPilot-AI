import { enumLabel } from '../displayText';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useSession } from '../auth';
import { useAssessments, type AttemptDraft } from '../assessmentWorkspace';
import { Card, PageTitle, Status } from '../components';
import { useResource } from '../useResource';
import type { AssessmentResult, CurriculumBenchmark, Difficulty } from '../assessmentContracts';

export function Assessments() {
  const { workspace, state } = useAssessments(); const { session } = useSession();
  const [query] = useSearchParams(); const navigate = useNavigate();
  const [formsRevision, setFormsRevision] = useState(0);
  const loadForms = useCallback((signal: AbortSignal) => session.curriculumBenchmarks(signal), [session]);
  const forms = useResource(loadForms, formsRevision);
  const refreshForms = () => setFormsRevision(value => value + 1);
  const mode = query.has('result') ? 'result' : query.has('attempt') ? 'attempt' : null;
  const requested = Number(mode ? query.get(mode) : 0);
  useEffect(() => {
    if (mode && Number.isSafeInteger(requested) && requested > 0) {
      if (mode === 'result') void workspace.review(requested); else void workspace.resume(requested);
    }
  }, [mode, requested, workspace]);
  const historyLoad = useCallback((signal: AbortSignal) => session.history(signal), [session]);
  const history = useResource(historyLoad, state.completionRevision);
  const drafts = Object.values(state.drafts).filter(draft => !draft.result);
  const active = state.active !== null ? state.drafts[state.active] : undefined;
  const practice = state.view === 'attempt' ? Boolean(active && active.practiceItemId !== null) : state.view === 'result' && state.resultPractice;
  const assessmentId = state.view === 'result' ? state.result?.assessment_id : state.view === 'attempt' ? active?.attempt.assessment_id : undefined;
  const form = forms.data?.find(row => row.id === assessmentId);
  return <><PageTitle title={practice ? 'Practice' : form?.title || (assessmentId ? 'Assessment' : 'Benchmark assessments')} description="Answer your question set and review saved results." />
    <details className="metric-definitions"><summary>Drafts, recovery, and selection</summary>
      <p>Answers and position stay in memory during internal navigation, separately for each student and attempt. Browser reload, logout, or session expiry loses unsaved selections and retained payloads. Keep the attempt ID to retrieve its safe questions later.</p>
      <p>Custom assessments use the first matching catalog questions. Curriculum forms use a fixed topic and difficulty mix. Questions and review use current catalog content. No per-question solving time is measured or submitted.</p>
    </details>
    {drafts.length > 0 && <aside className="draft-switcher" aria-label="In-memory assessment attempts"><strong>Continue an attempt</strong><p>Each draft is kept separately when you switch or start another benchmark.</p>
      <div className="form-actions">{drafts.map(draft => <button className="button secondary" key={`${draft.studentId}:${draft.attempt.attempt_id}`} disabled={state.busy}
        onClick={() => { navigate('/assessments'); workspace.select(draft.attempt.attempt_id); }}>Attempt {draft.attempt.attempt_id} · {draft.pending ? 'pending confirmation' : `${Object.keys(draft.answers).length} answered`}</button>)}</div></aside>}
    {mode && (!Number.isSafeInteger(requested) || requested < 1) && <Status error>That attempt identifier is invalid. Enter a positive attempt ID below.</Status>}
    {state.message && <Status error={!state.result}>{state.message}</Status>}
    {state.busy && <Status>Request in progress. Do not resend a write while its outcome is unknown.</Status>}
    {state.view === 'result' && state.result ? <ResultReview form={form} practice={state.resultPractice} result={state.result} another={() => { navigate('/assessments'); workspace.setup(); }} /> :
      state.view === 'attempt' && active ? <ActiveAttempt draft={active} form={form} /> : <Setup forms={forms} refreshForms={refreshForms} />}
    <Card title="Saved assessment history" className="assessment-history">
      {history.loading && <Status>Loading completed attempts…</Status>}
      {history.error && <Status error>{history.error}</Status>}
      {history.data && (history.data.length ? <ul className="result-history">{history.data.slice(0,10).map(result => <li key={result.attempt_id}>
        <div><strong>{result.assessment_title}</strong><small>Attempt {result.attempt_id} · {result.score === null ? 'Score unavailable' : `${result.score}%`} · {new Date(result.completed_at).toLocaleDateString()}</small></div>
        <button className="button secondary" disabled={state.busy} onClick={() => { navigate('/assessments'); void workspace.review(result.attempt_id); }}>Review result</button>
      </li>)}</ul> : <p className="muted">No completed assessments yet.</p>)}
    </Card>
  </>;
}

function Setup({ forms, refreshForms }: { forms: { data?: CurriculumBenchmark[]; loading: boolean; error?: string }; refreshForms: () => void }) {
  const { session } = useSession(); const { workspace, state } = useAssessments();
  const [subjectId, setSubjectId] = useState<number | null>(null);
  const [topicId, setTopicId] = useState<number | null>(null);
  const [difficulty, setDifficulty] = useState<Difficulty | ''>(''); const [count, setCount] = useState(4);
  const [knownId, setKnownId] = useState(''); const [acknowledged, setAcknowledged] = useState(false);
  const [revision, setRevision] = useState(0);
  const loadSubjects = useCallback((signal: AbortSignal) => session.subjects(signal), [session]);
  const catalog = useResource(loadSubjects, revision);
  const loadTopics = useCallback((signal: AbortSignal) => subjectId === null ? Promise.resolve([]) : session.topics(subjectId, signal), [session, subjectId]);
  const topicList = useResource(loadTopics, revision);
  const filterKey = `${subjectId}:${topicId}:${difficulty}`;
  const loadQuestions = useCallback(async (signal: AbortSignal) => ({ key: filterKey, questions: subjectId === null ? [] : await session.questions({
    subject_id: subjectId, ...(topicId === null ? {} : { topic_id: topicId }), ...(difficulty ? { difficulty } : {}),
  }, signal) }), [session, subjectId, topicId, difficulty, filterKey]);
  const matches = useResource(loadQuestions, revision);
  const questions = matches.data?.key === filterKey ? matches.data.questions : [];
  const chosenCount = questions.length ? Math.min(Math.max(1, count), questions.length) : 0;
  const selectionReady = !matches.loading && !matches.error && questions.length > 0 && subjectId !== null;
  const launchBlocked = state.busy || state.launch.phase !== 'idle';
  const resume = (event: FormEvent) => { event.preventDefault(); const id = Number(knownId); if (Number.isSafeInteger(id) && id > 0) void workspace.resume(id); };
  return <><Card title="Curriculum assessments">
    {forms.loading && <Status>Loading curriculum assessments…</Status>}
    {forms.error && <><Status error>Curriculum assessments could not be loaded. {forms.error}</Status>
      <button className="button secondary" disabled={forms.loading || state.busy} onClick={refreshForms}>Retry curriculum assessments</button></>}
    {forms.data?.length === 0 && <p>No curriculum forms are available in this catalog. Custom benchmarks remain available below.</p>}
    {forms.data && forms.data.length > 0 && <>
      <p>Start with the scored curriculum benchmark. After study and scored path practice, choose the separate curriculum reassessment. Lesson self-checks are ungraded; they do not submit either form.</p>
      <div className="form-actions">{forms.data.map(form => <button className="button secondary" key={form.id}
        disabled={launchBlocked} onClick={() => void workspace.startCurriculum(form)}>{form.title}</button>)}</div>
    </>}
  </Card><Card title="Set up a benchmark">
    <button className="text-button" disabled={state.busy} onClick={() => { setRevision(value => value + 1); refreshForms(); }}>Refresh catalog</button>
    {catalog.loading && <Status>Loading subjects…</Status>}
    {catalog.error && <Status error>{catalog.error}</Status>}
    {catalog.data?.length === 0 && <Status>No subjects are available yet.</Status>}
    <div className="assessment-filters">
      <div className="field"><label htmlFor="assessment-subject">Subject</label><select id="assessment-subject" value={subjectId ?? ''} disabled={launchBlocked} onChange={e => {
        setSubjectId(e.target.value ? Number(e.target.value) : null); setTopicId(null); setDifficulty(''); setCount(4);
      }}><option value="">Choose a subject</option>{catalog.data?.map(subject => <option key={subject.id} value={subject.id}>{subject.name}</option>)}</select></div>
      <div className="field"><label htmlFor="assessment-topic">Topic</label><select id="assessment-topic" value={topicId ?? ''} disabled={launchBlocked || subjectId === null || topicList.loading} onChange={e => {
        setTopicId(e.target.value ? Number(e.target.value) : null); setCount(4);
      }}><option value="">All topics</option>{topicList.data?.filter(topic => topic.subject_id === subjectId).map(topic => <option key={topic.id} value={topic.id}>{topic.name}</option>)}</select></div>
      <div className="field"><label htmlFor="assessment-difficulty">Difficulty</label><select id="assessment-difficulty" value={difficulty} disabled={launchBlocked || subjectId === null} onChange={e => { setDifficulty(e.target.value as Difficulty | ''); setCount(4); }}>
        <option value="">All difficulties</option>{['easy','medium','hard'].map(value => <option key={value} value={value}>{enumLabel(value)}</option>)}</select></div>
    </div>
    {topicList.error && <Status error>{topicList.error}</Status>}
    {matches.error && <Status error>{matches.error}</Status>}
    {subjectId !== null && (matches.loading ? <Status>Checking matching questions…</Status> : !matches.error && <p className="availability" role="status">{questions.length} stored questions match these filters.</p>)}
    {subjectId !== null && !matches.loading && !matches.error && !questions.length && <Status>No matching questions. Try another topic, difficulty, or subject.</Status>}
    {questions.length > 0 && <div className="field question-count"><label htmlFor="assessment-count">Number of questions</label><input id="assessment-count" type="number" min={1} max={questions.length} value={chosenCount} disabled={launchBlocked} onChange={e => setCount(Number(e.target.value) || 1)} /></div>}
    <p className="help-text">First matching questions in catalog order. Unanswered benchmark questions count as incorrect.</p>
    <button className="button primary" disabled={!selectionReady || launchBlocked} onClick={() => {
      const subject = catalog.data?.find(row => row.id === subjectId);
      if (subject && chosenCount) void workspace.start(subject.id, `${subject.name} benchmark`, questions.slice(0, chosenCount).map(q => q.id));
    }}>Create and start benchmark</button>
    {state.launch.phase === 'uncertain' && <div className="launch-recovery"><Status error>{state.launch.message}</Status>
      <label className="confirmation"><input type="checkbox" checked={acknowledged} onChange={e => setAcknowledged(e.target.checked)} />I understand a definition or attempt may already exist. I explicitly choose to return to setup for a new benchmark.</label>
      <button className="button secondary" disabled={!acknowledged || state.busy} onClick={() => { workspace.resetLaunch(); setAcknowledged(false); }}>Return to setup without retrying</button></div>}
    </Card>
    <Card title="Retrieve a known attempt" className="known-attempt"><p className="muted">Enter an attempt ID you already know. Only owned safe content is returned; this does not discover unfinished attempts or create a new one.</p>
      <form className="form-actions" onSubmit={resume}><div className="field"><label htmlFor="known-attempt-id">Attempt ID</label><input id="known-attempt-id" type="number" min={1} step={1} required value={knownId} onChange={e => setKnownId(e.target.value)} /></div>
        <button className="button secondary" disabled={state.busy || !Number.isSafeInteger(Number(knownId)) || Number(knownId) < 1}>Retrieve owned attempt</button></form></Card>
  </>;
}

function ActiveAttempt({ draft, form }: { draft: AttemptDraft; form?: CurriculumBenchmark }) {
  const { workspace, state } = useAssessments(); const navigate = useNavigate();
  const practice = draft.practiceItemId !== null;
  const id = draft.attempt.attempt_id; const questions = draft.attempt.questions;
  const question = questions[draft.position]; const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, [id, draft.position, Boolean(draft.pending)]);
  if (draft.pending) return <Card title={`Attempt ${id} · submission recovery`} titleRef={heading}>
    <Status error>{draft.message || 'Submission is awaiting confirmation. Original answers are retained and editing is locked.'}</Status>
    <p>{draft.pending.answers.length} retained answers / {questions.length} assessed questions. No invented timing was included.</p>
    <div className="form-actions">{practice && <Link className="button secondary" to="/learning-path">Return to learning path</Link>}<button className="button primary" disabled={state.busy} onClick={() => void workspace.check(id)}>Check saved result</button>
      <button className="button secondary" disabled={state.busy || draft.blocked} onClick={() => void workspace.retry(id)}>Retry identical submission</button>
      <button className="button secondary" disabled={state.busy} onClick={() => { navigate('/assessments'); workspace.setup(); }}>Back to setup (keep pending payload)</button></div>
    {draft.blocked && <p className="muted">A definitive rejection blocks further writes for this retained payload. Check the saved result or contact support; it cannot overwrite completed work.</p>}
  </Card>;
  return <Card className="active-assessment"><div className="heading-row"><div><span className="eyebrow">Attempt {id}</span><h2 ref={heading} tabIndex={-1}>Question {draft.position + 1} of {questions.length}</h2></div>
    <span role="status" className="answer-count">{Object.keys(draft.answers).length} answered · {questions.length - Object.keys(draft.answers).length} unanswered</span></div>
    {draft.message && <Status>{draft.message}</Status>}
    <p className="help-text">{practice ? 'Scored learning-path practice' : form?.title || 'Scored assessment'} · Answers are graded only on submission.</p>
    <p className="muted">{enumLabel(question.difficulty)} · Attempt ID {id}. Keep this ID for owned retrieval after a reload.</p>
    <pre className="question-prompt">{question.prompt}</pre>
    <fieldset className="answer-options" disabled={state.busy}><legend>Choose an answer</legend>
      {question.options.map((option, index) => <label key={`${id}:${question.id}:${index}`} className={draft.answers[question.id] === option ? 'option selected' : 'option'}>
        <input type="radio" name={`student-${draft.studentId}-attempt-${id}-question-${question.id}`} checked={draft.answers[question.id] === option}
          onChange={() => workspace.answer(id, question.id, option)} /><span><span className="option-label">Option {index + 1}</span><span className="literal-content">{option}</span></span></label>)}
    </fieldset>
    <div className="form-actions"><button className="button secondary" disabled={state.busy || draft.answers[question.id] === undefined} onClick={() => workspace.answer(id, question.id, null)}>Clear answer</button>
      <span className="muted">{draft.answers[question.id] === undefined ? 'Not answered' : 'Answer selected'}</span></div>
    <div className="question-navigation"><button className="button secondary" disabled={state.busy || draft.position === 0} onClick={() => workspace.position(id, draft.position - 1)}>Previous question</button>
      <div className="field"><label htmlFor="question-position">Question</label><select id="question-position" value={draft.position} disabled={state.busy} onChange={e => workspace.position(id, Number(e.target.value))}>{questions.map((q,index) => <option key={q.id} value={index}>Question {index + 1} of {questions.length}</option>)}</select></div>
      <button className="button secondary" disabled={state.busy || draft.position === questions.length - 1} onClick={() => workspace.position(id, draft.position + 1)}>Next question</button></div>
    <p className="help-text">{practice ? 'Answer every question to finish practice. Completion does not establish correctness or mastery.' : 'Unanswered questions count as incorrect. Submit uses every assessed question in the denominator.'} Unsaved selections survive internal navigation only.</p>
    {practice && <p className="help-text">Completing this practice updates topic evidence and path completion progress. Submit a new benchmark to regenerate recommendations and your learning path.</p>}
    <div className="form-actions">{practice && <Link className="button secondary" to="/learning-path">Return to learning path</Link>}<button className="button primary" disabled={state.busy || (practice && questions.some(q => draft.answers[q.id] === undefined))} onClick={() => void workspace.submit(id)}>{practice ? 'Submit practice' : form?.phase === 'reassessment' ? 'Submit reassessment' : 'Submit assessment'}</button>
      <button className="button secondary" disabled={state.busy} onClick={() => { navigate('/assessments'); workspace.setup(); }}>Another assessment (keep this draft)</button></div>
  </Card>;
}

function ResultReview({ result, another, practice, form }: { result: AssessmentResult; another: () => void; practice: boolean; form?: CurriculumBenchmark }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, [result.attempt_id, form?.title]);
  const correct = result.topic_performance.reduce((sum, topic) => sum + topic.correct_answers, 0);
  return <><Card title={`${practice ? 'Learning-path practice' : form?.title || 'Assessment'} result · attempt ${result.attempt_id}`} titleRef={heading}><div className="result-summary"><strong className="result-score">{result.score}%</strong><div><p>{correct} correct / {result.total_questions} assessed questions</p>
    <p>{result.answered_questions} answered · {result.total_questions - result.answered_questions} unanswered</p></div></div>
    <details className="metric-definitions"><summary>About this saved result</summary><p>Score and correctness come from FastAPI. Review text, options, keys, and explanations use the current catalog, not immutable historical snapshots. A completed assessment is evidence, not proof of mastery.</p></details>
    <p className="help-text">{practice ? 'This practice updated topic evidence and path completion progress. Submit a new benchmark to regenerate recommendations and your learning path.' : form?.phase === 'reassessment' ? 'This scored curriculum reassessment regenerated recommendations and your learning path. Compare saved evidence in Analytics.' : 'Scored assessment submissions update saved evidence and recommendations.'}</p>
    <div className="form-actions">{practice && <Link className="button primary" to="/learning-path">Return to learning path</Link>}<Link className="button secondary" to="/dashboard">Return to dashboard</Link><Link className="button secondary" to="/analytics">View analytics</Link><button className="button secondary" onClick={another}>Start another assessment</button></div></Card>
    <section className="answer-review" aria-label="Complete question review">{result.answers.map((answer,index) => <Card key={answer.question_id} title={`Question ${index + 1} of ${result.total_questions} · ${answer.selected_answer === null ? 'Not answered' : answer.is_correct ? 'Correct' : 'Incorrect'}`}>
      <pre className="question-prompt">{answer.prompt}</pre><ol className="review-options">{answer.options.map((option,n) => <li key={n}><span className="literal-content">{option}</span></li>)}</ol>
      <dl className="review-details"><dt>Your answer</dt><dd className="literal-content">{answer.selected_answer === null ? 'Not answered' : answer.selected_answer}</dd><dt>Correct answer</dt><dd className="literal-content">{answer.correct_answer}</dd>
        <dt>Explanation</dt><dd className="literal-content">{answer.explanation || 'No explanation is available.'}</dd></dl>
    </Card>)}</section></>;
}
