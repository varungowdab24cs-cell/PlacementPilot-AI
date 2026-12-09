import { enumLabel } from '../displayText';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ApiError, NoRecommendedFocus } from '../api';
import { useSession } from '../auth';
import { useAssessments } from '../assessmentWorkspace';
import { Card, PageTitle, Status } from '../components';
import { CurriculumLesson } from '../CurriculumLesson';
import { useResource } from '../useResource';
import type { LearningLink } from '../pathContracts';
import type { Topic } from '../assessmentContracts';
import type { Mastery } from '../contracts';

export function LearningPathPage() {
  const { session } = useSession(); const { workspace, state } = useAssessments(); const navigate = useNavigate();
  const mounted = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const [revision, setRevision] = useState(0);
  const load = useCallback(async (signal: AbortSignal) => {
    try {
      const path = await session.learningPath(signal);
      if (signal.aborted) throw new DOMException('Cancelled','AbortError');
      workspace.reconcilePractice(path);
      return path;
    } catch (error) {
      if (error instanceof NoRecommendedFocus) return 'no_focus' as const;
      if (error instanceof ApiError && error.status === 404) {
        const history = await session.history(signal);
        if (history.length) throw new ApiError(404, 'Your benchmark is saved, but no active path is available. Refresh or contact support.');
        return null;
      }
      throw error;
    }
  }, [session, workspace]);
  const path = useResource(load, revision + state.completionRevision);
  const loadTopics = useCallback((signal: AbortSignal) => session.learningTopics(signal), [session]);
  const loadMastery = useCallback((signal: AbortSignal) => session.mastery(signal), [session]);
  const topics = useResource(loadTopics, revision + state.completionRevision);
  const mastery = useResource(loadMastery, revision + state.completionRevision);
  const activePath = path.data && path.data !== 'no_focus' ? path.data : null;
  // One request per unique topic per load, shared by all matching activities.
  const loadLinks = useCallback(async (signal: AbortSignal) => {
    const entries = await Promise.all([...new Set(activePath?.items.map(i => i.topic_id) || [])].map(async id => {
      try {
        const links = await session.learningLinks(id, signal);
        if (links.some(link => link.topic_id !== id)) throw new ApiError(502, 'Resource topic did not match.');
        return [id, { links }] as const;
      } catch { return [id, { error:true }] as const; }
    }));
    return Object.fromEntries(entries) as Record<number, { links?: LearningLink[]; error?: boolean }>;
  }, [session, activePath]);
  const resources = useResource(loadLinks);
  const items = [...(activePath?.items || [])].sort((a,b) => Number(b.practice_state === 'in_progress') - Number(a.practice_state === 'in_progress') || a.position-b.position);
  return <><div className="heading-row"><PageTitle title="Your learning path" description="Learn a topic, then finish focused practice." />
    <button className="button secondary" aria-describedby="path-refresh-help" disabled={path.loading || state.busy} onClick={() => setRevision(v => v+1)}>Refresh path</button></div>
    <p id="path-refresh-help" className="help-text">Refresh path reloads your saved path; it does not generate new recommendations.</p>
    {path.loading && <Status>Loading your learning path…</Status>}
    {path.error && <Status error>{path.error} Use Refresh path to try again.</Status>}
    {path.data === null && <Card title="Build your first path"><p>Complete a benchmark to establish topic evidence. Your path will appear here.</p><Link className="button primary" to="/assessments">Go to assessments</Link></Card>}
    {path.data === 'no_focus' && <Card title="No current recommended focus"><p>No activities are currently recommended from your saved evidence. This does not establish proficiency across all topics. Saved results remain available.</p><Link to="/assessments">View assessments and saved results</Link></Card>}
    {state.message && <Status error={state.uncertainPractice !== null}>{state.message}</Status>}
    {state.busy && <Status>Opening your owned practice. Please wait…</Status>}
    {activePath && <><Card title={activePath.title}><div className="heading-row"><strong>{activePath.completed_items} / {activePath.total_items} activities complete</strong><span>{activePath.progress}%</span></div>
      <progress aria-label="Learning path completion" max={100} value={activePath.progress} />
      <p className="help-text">Completion means finishing practice. Correctness and estimated mastery are separate.</p></Card>
      <p className="help-text">Completing path practice updates topic evidence and completion progress. Submit a new benchmark to regenerate recommendations and your learning path.</p>
      {items.some(i => i.practice_state === 'in_progress') && <Status>Unfinished practice appears first. Resume the same attempt; drafts stay separate during internal navigation. After reload or sign-in, unsaved selections are not retained.</Status>}
      {!items.length && <Status>No activities are available in this path. Try a benchmark or contact support.</Status>}
      <section className="path-list" aria-label="Learning path activities">{items.map(item => {
        const completed = item.practice_state === 'completed';
        const res = resources.data?.[item.topic_id];
        return <Card key={item.id} title={item.topic_name} className="path-activity"><div className="heading-row"><span>{enumLabel(item.difficulty)} · {enumLabel(item.activity_type)}</span><strong>{enumLabel(item.practice_state)}</strong></div>
          <p>{item.title}</p>
          <PrerequisiteEvidence topicId={item.topic_id} topics={topics.data} mastery={mastery.data}
            loading={topics.loading || mastery.loading} failed={Boolean(topics.error || mastery.error)} />
          <details><summary>Why this activity?</summary><p>{item.rationale}</p></details>
          <p className="help-text">{item.available_questions} matching MCQs · Activity status: {enumLabel(item.status)}</p>
          {item.unavailable_reason && <Status>{item.unavailable_reason}</Status>}
          {item.activity_type !== 'practice' && <p>This activity type is not supported as MCQ practice here.</p>}
          {(completed || (item.activity_type === 'practice' && (item.practice_state === 'in_progress' || (!item.unavailable_reason && item.available_questions > 0)))) &&
            <button className="button primary" disabled={state.busy || state.uncertainPractice !== null || path.loading} onClick={async () => {
              if (await workspace.practice(item) && mounted.current) navigate('/assessments');
            }}>{completed ? 'Review result' : item.practice_state === 'in_progress' ? 'Resume practice' : 'Start practice'}</button>}
          <details className="topic-links"><summary>Learn this topic</summary>
            <CurriculumLesson topic={item.topic_name} />
            {resources.loading && <Status>Loading curated links…</Status>}
            {(resources.error || res?.error) && <Status error>Learning links could not be loaded. Refresh the path to try again.</Status>}
            {res?.links && (res.links.length ? <ul>{res.links.map(link => <li key={link.id}><a href={link.url} target="_blank" rel="noopener noreferrer">{link.title} ↗</a><small>{link.provider}</small><p>{link.description}</p></li>)}</ul> : <p>No curated links for this topic yet.</p>)}
            <p className="help-text">External content may change. Opening a link is not tracked as completion.</p>
          </details></Card>;
      })}</section></>}
  </>;
}

function PrerequisiteEvidence({ topicId, topics, mastery, loading, failed }: {
  topicId: number; topics?: Topic[]; mastery?: Mastery; loading: boolean; failed: boolean;
}) {
  if (loading) return <p className="help-text">Loading prerequisite evidence…</p>;
  const topic = topics?.find(row => row.id === topicId);
  if (failed || topic?.prerequisite_topic_id === undefined) return <p className="help-text">Prerequisite evidence unavailable. Refresh the path to try again; this does not establish readiness.</p>;
  if (topic.prerequisite_topic_id === null) return <p className="help-text">No prerequisite is recorded for this topic.</p>;
  const prerequisite = topics?.find(row => row.id === topic.prerequisite_topic_id);
  if (!prerequisite) return <p className="help-text">Prerequisite details unavailable. Refresh the path to try again.</p>;
  const evidence = mastery?.topics.find(row => row.topic_id === prerequisite.id);
  return <p className="help-text">Prerequisite: {prerequisite.name} · {evidence?.is_sufficient && evidence.mastery_score !== null
    ? `${enumLabel(evidence.mastery_level)} estimated mastery (${evidence.mastery_score}%)`
    : 'Insufficient evidence'}. Completing an activity alone does not establish prerequisite mastery.</p>;
}
