import { enumLabel } from '../displayText';
import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { useSession } from '../auth';
import { Card, LegacyLink, PageTitle, Status } from '../components';
import { useResource } from '../useResource';
import { useProfile } from '../shell';
import { useAssessments } from '../assessmentWorkspace';

const percentage = (value: number | null) => value === null ? 'Unavailable' : `${Number(value.toFixed(1))}%`;
export function Dashboard() {
  const { session } = useSession(); const { student } = useProfile();
  const { state: assessmentState } = useAssessments();
  const [revision, setRevision] = useState(0);
  const load = useCallback(async (signal: AbortSignal) => {
    const [metrics, history, recommendations] = await Promise.all([
      session.mastery(signal), session.history(signal), session.recommendations(signal),
    ]);
    return { metrics, history, recommendations };
  }, [session]);
  const { data, error, loading } = useResource(load, revision + assessmentState.completionRevision);
  return <><div className="heading-row"><PageTitle title="Your preparation, at a glance" description={`Welcome back, ${student.full_name}. Here’s the evidence so far.`} />
    <button className="button secondary" onClick={() => setRevision(v => v + 1)} disabled={loading}>Refresh overview</button></div>
    {loading && <Status>Loading your overview…</Status>}
    {error && <Status error>{error} Use Refresh overview to try again.</Status>}
    {data && <>
      <div className="metric-grid">
        <Card className="metric featured"><span className="metric-label">Observed accuracy</span><strong>{percentage(data.metrics.observed_accuracy)}</strong>
          <p>{data.metrics.correct_answers} correct / {data.metrics.assessed_questions} assessed questions</p><small>Unanswered questions included</small></Card>
        <Card className="metric"><span className="metric-label">Estimated mastery</span><strong>{percentage(data.metrics.overall_score)}</strong>
          <p>{data.metrics.classified_topics ? 'Classified topics only' : 'Insufficient evidence'}</p><small>Not an overall accuracy score</small></Card>
        <Card className="metric"><span className="metric-label">Topic coverage</span><strong>{data.metrics.classified_topics}<span className="metric-unit"> classified</span></strong>
          <p>{data.metrics.assessed_topics} assessed / {data.metrics.available_topics} available MCQ topics</p><small>Evidence scope, not proficiency across all topics</small></Card>
        <Card className="metric"><span className="metric-label">MCQ path activities</span><strong>{data.metrics.completed_mcq_activities}<span className="metric-unit"> completed</span></strong>
          <p>Practice finished</p><small>Completion does not establish correctness or mastery</small></Card>
      </div>
      <details className="metric-definitions"><summary>How to read these metrics</summary>
        <p>Observed accuracy uses all assessed questions in persisted completed attempts, including unanswered questions. MCQ path practice is counted once.</p>
        <p>Estimated mastery averages classified topics meeting the evidence threshold, using the backend’s accuracy, consistency, and eligible practice evidence. Unavailable mastery is not zero performance. Estimates do not establish proficiency across the entire catalog.</p>
        <p>{data.metrics.completed_attempts} completed attempts are included. Repeated scores do not prove learning improvement. No measured per-question solving time is available.</p>
      </details>
      <div className="content-grid"><Card title="Recent results">
        {data.history.length ? <div className="table-scroll"><table><caption className="visually-hidden">Recent completed assessment results</caption><thead><tr><th>Assessment</th><th>Score</th><th>Answered</th><th>Completed</th></tr></thead>
          <tbody>{[...data.history].sort((a,b) => Date.parse(b.completed_at)-Date.parse(a.completed_at) || b.attempt_id-a.attempt_id).slice(0,5).map(item => <tr key={item.attempt_id}>
            <th scope="row"><Link to={`/assessments?result=${item.attempt_id}`}>{item.assessment_title}</Link></th><td>{percentage(item.score)}</td><td>{item.answered_questions}</td><td>{new Date(item.completed_at).toLocaleDateString()}</td></tr>)}</tbody></table></div>
          : <div className="empty-state"><span className="empty-symbol" aria-hidden="true">↗</span><h3>Your first result starts the story</h3><p>Complete a benchmark assessment to see saved results here.</p><Link to="/assessments">Set up an assessment</Link></div>}
      </Card><Card title="Recommended focus">
        {data.recommendations.length ? <ul className="focus-list">{data.recommendations.slice(0,3).map(item => <li key={item.id}>
          <span className="badge">{enumLabel(item.difficulty)}</span><h3>{item.title}</h3><p>{item.rationale}</p></li>)}</ul>
          : <div className="empty-state">{data.metrics.completed_attempts === 0 ? <><h3>A plan needs evidence</h3><p>Complete a benchmark to build your topic-level starting plan.</p></> :
            data.metrics.classified_topics === 0 ? <><h3>More topic evidence is needed</h3><p>No current recommended focus is saved. Topic mastery estimates are unavailable until the evidence threshold is met.</p></> :
            <><h3>No current recommended focus</h3><p>No activities are currently recommended from your saved evidence. This does not establish proficiency across all topics.</p></>}</div>}
      </Card></div>
      <Card title="Topic evidence">
        {data.metrics.topics.length ? <ul className="topic-list">{data.metrics.topics.map(topic => <li key={topic.topic_id}><div><strong>{topic.topic_name}</strong><small>{topic.assessment_count} topic assessment attempts</small></div>
          <div><span>{percentage(topic.mastery_score)}</span><span className="badge neutral">{topic.is_sufficient ? enumLabel(topic.mastery_level) : 'Insufficient evidence'}</span></div></li>)}</ul>
          : <p className="muted">No topic evidence yet. An empty record is not zero performance.</p>}
      </Card>
    </>}
    <LegacyLink />
    <p className="footer-note">Your goals belong in the plan. <Link to="/profile">Update your profile</Link></p>
  </>;
}
