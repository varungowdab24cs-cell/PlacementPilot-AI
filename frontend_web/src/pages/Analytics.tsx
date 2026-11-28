import { enumLabel } from '../displayText';
import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { useSession } from '../auth';
import { Card, PageTitle, Status } from '../components';
import { useResource } from '../useResource';

const percentage = (v: number | null) => v === null ? 'Unavailable' : `${Number(v.toFixed(1))}%`;
export function Analytics() {
  const { session } = useSession();
  const [revision, setRevision] = useState(0);
  const load = useCallback(async (signal: AbortSignal) => {
    const [mastery, practice, research] = await Promise.all([
      session.analyticsMastery(signal), session.codingStats(signal), session.studentAnalytics(signal),
    ]);
    return { mastery, practice, research };
  }, [session]);
  const { data, error, loading } = useResource(load, revision);
  return <><div className="heading-row"><PageTitle title="My analytics" description="Review the saved evidence behind your preparation progress." />
    <button className="button secondary" disabled={loading} onClick={() => setRevision(v => v + 1)}>Refresh analytics</button></div>
    {loading && <Status>Loading your analytics.</Status>}
    {error && <Status error>{error} Use Refresh analytics to try again.</Status>}
    {data && <>
      <div className="metric-grid">
        <Card className="metric"><span className="metric-label">Observed accuracy</span><strong>{percentage(data.mastery.observed_accuracy)}</strong><p>{data.mastery.correct_answers} correct / {data.mastery.assessed_questions} assessed questions</p></Card>
        <Card className="metric"><span className="metric-label">Estimated mastery</span><strong>{percentage(data.mastery.overall_score)}</strong><p>{data.mastery.classified_topics} classified topics</p></Card>
        <Card className="metric"><span className="metric-label">MCQ topic coverage</span><strong>{data.mastery.assessed_topics} / {data.mastery.available_topics}</strong><p>Assessed / available topics</p></Card>
        <Card className="metric"><span className="metric-label">DSA solved records</span><strong>{data.practice.solved}</strong><p>{data.practice.self_reported_count} self-reported records / {data.practice.verified_count} verified records</p><small>Self-reported outcomes do not establish verified proficiency.</small></Card>
      </div>
      <p>Observed accuracy includes unanswered questions and counts MCQ path practice once. Estimated mastery covers classified topics with sufficient evidence; unavailable is not zero.</p>
      <p>Repeated scores describe observed performance; they do not prove learning improvement. Per-question solving time is unavailable.</p>
      <Card title="Pre-test and post-test"><p>Scores appear after experiment-tagged assessments. A difference alone does not establish learning effectiveness.</p>
        <dl><dt>Pre-test</dt><dd>{percentage(data.research.pre_test_score)}</dd><dt>Post-test</dt><dd>{percentage(data.research.post_test_score)}</dd></dl>
      </Card>
      <Card title="Assessment accuracy and answer coverage">
        {data.research.assessment_history.length ? <div className="table-scroll"><table><caption className="visually-hidden">Completed assessment evidence</caption>
          <thead><tr><th>Assessment</th><th>Phase</th><th>Accuracy</th><th>Answered / assessed</th><th>Answer coverage</th><th>Completed</th></tr></thead>
          <tbody>{data.research.assessment_history.map(row => <tr key={row.attempt_id}><th scope="row"><Link to={`/assessments?result=${row.attempt_id}`}>{row.assessment_title}</Link></th><td>{row.phase === 'pre' ? 'Pre-test' : row.phase === 'post' ? 'Post-test' : 'Unassigned'}</td><td>{percentage(row.score)}</td><td>{row.answered_questions} / {row.total_questions}</td><td>{percentage(row.completion_rate)}</td><td>{new Date(row.completed_at).toLocaleString()}</td></tr>)}</tbody>
        </table></div> : <p>No completed assessment history is available yet. <Link to="/assessments">Start a benchmark</Link></p>}
      </Card>
      <Card title="Topic mastery estimates"><p>Topic accuracy is the mean of completed attempt percentages, including unanswered questions; it may differ from question-weighted overall accuracy. Practice completion is the non-MCQ practice component, not proficiency.</p>
        {data.mastery.topics.length ? <div className="table-scroll"><table><caption className="visually-hidden">Topic evidence and mastery components</caption><thead><tr><th>Topic</th><th>Estimated mastery</th><th>Evidence</th><th>Mean attempt accuracy</th><th>Consistency</th><th>Practice completion</th><th>Completed topic attempts</th></tr></thead><tbody>
          {data.mastery.topics.map(t => <tr key={t.topic_id}><th scope="row">{t.topic_name}</th><td>{t.is_sufficient ? percentage(t.mastery_score) : 'Unavailable'}</td><td>{t.is_sufficient ? enumLabel(t.mastery_level) : 'Insufficient evidence'}</td><td>{percentage(t.accuracy)}</td><td>{percentage(t.consistency)}</td><td>{percentage(t.practice_completion)}</td><td>{t.assessment_count}</td></tr>)}
        </tbody></table></div> : <p>No topic evidence is available yet.</p>}
      </Card>
      <Card title="Mastery estimates over time">
        {data.research.topic_mastery_history.some(t => t.is_sufficient && t.score !== null) ? <div className="table-scroll"><table><caption className="visually-hidden">Saved sufficient mastery snapshots</caption><thead><tr><th>Recorded</th><th>Topic</th><th>Estimated mastery</th></tr></thead><tbody>
          {data.research.topic_mastery_history.filter(t => t.is_sufficient && t.score !== null).map((t, i) => <tr key={`${t.topic_id}-${t.recorded_at}-${i}`}><td>{new Date(t.recorded_at).toLocaleString()}</td><th scope="row">{t.topic_name}</th><td>{percentage(t.score)}</td></tr>)}
        </tbody></table></div> : <p>No sufficient mastery snapshots are available yet.</p>}
      </Card>
    </>}
  </>;
}
