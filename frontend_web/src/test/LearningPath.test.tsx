import { StrictMode } from 'react';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { App } from '../App';
import { ApiError, StudentSession, safeDestination } from '../api';
import { AssessmentWorkspace } from '../assessmentWorkspace';
import { learningLinks, learningPath, type PathItem } from '../pathContracts';
import { attempt, questions, result } from './assessmentFixtures';
import { student, json, emptyMetrics } from './fixtures';

export const item: PathItem = { id:19, topic_id:1, topic_name:'Loops', title:'Practice loops', activity_type:'practice', difficulty:'easy', rationale:'Build topic evidence.', position:1, status:'pending', practice_state:'not_started', attempt_id:null, result_attempt_id:null, available_questions:2, unavailable_reason:null };
const path = () => ({ id:1, title:'Your focused plan', status:'active', completed_items:0, total_items:1, progress:0, items:[{...item}] });
const safe = {...attempt, learning_path_item_id:19};
const practiceResult = {...result, score:100, answered_questions:2,
  answers:result.answers.map(a=>({...a,selected_answer:a.correct_answer,is_correct:true})),
  topic_performance:result.topic_performance.map(t=>({...t,answered_questions:2,correct_answers:2,score:100}))};
const link = {id:1,topic_id:1,title:'Python tutorial',provider:'Python',description:'Review loops.',url:'https://docs.python.org/3/tutorial/controlflow.html',resource_type:'learning_link'};
const sessions: StudentSession[] = [];
afterEach(() => { sessions.forEach(s => s.logout()); sessions.length=0; });
function session() { const s=new StudentSession(); s.authenticate('synthetic',3600); sessions.push(s); return s; }
function backend(options: { noPath?: boolean; emptyLinks?: boolean; linkError?: boolean; unavailable?: boolean; unsupported?: boolean; repeated?: boolean; startLost?: boolean; attemptError?: number } = {}) {
  const plan=path(); if (options.repeated) { plan.items.push({...item,id:20,position:2}); plan.total_items=2; }
  if (options.unavailable) {plan.items[0].available_questions=0; plan.items[0].unavailable_reason='No matching MCQs.';}
  if (options.unsupported) plan.items[0].activity_type='video';
  let completed=false; let started=false;
  const fetcher=vi.spyOn(globalThis,'fetch').mockImplementation(async (input, init) => {
    const url=String(input);
    if (url==='/api/students/me') return json(student);
    if (url==='/api/adaptive/learning-path') return options.noPath ? json({},404) : json(plan);
    if (url==='/api/topics/1/resources') return options.linkError ? json({},503) : json(options.emptyLinks ? [] : [link]);
    if (url==='/api/adaptive/learning-path/items/19/start') {
      started=true; plan.items[0]={...item,practice_state:'in_progress',attempt_id:8};
      if (options.startLost) throw new TypeError('lost'); return json(safe);
    }
    if (url==='/api/assessments/attempts/8') return options.attemptError ? json({},options.attemptError) : json({...safe,status:completed ? 'completed':'in_progress',completed_at:completed?result.completed_at:null,result_attempt_id:completed?8:null});
    if (url==='/api/assessments/8/submit') {
      completed=true; plan.items[0]={...item,practice_state:'completed',attempt_id:8,result_attempt_id:8,status:'completed'};
      plan.completed_items=1; plan.progress=100;
      return json(practiceResult);
    }
    if (url==='/api/assessments/attempts/8/result') return completed ? json(practiceResult) : json({},409);
    if (url==='/api/assessments/history') return json([]);
    if (url==='/api/adaptive/mastery') return json({...emptyMetrics,completed_mcq_activities:completed?1:0});
    if (url==='/api/adaptive/recommendations') return json([]);
    if (url==='/api/subjects') return json([]);
    if (url==='/api/topics' || url==='/api/assessments/curriculum') return json([]);
    throw new Error('Unexpected '+url+' '+init?.method);
  });
  return {fetcher,plan,wasStarted:()=>started};
}
function mount() {const s=session(); render(<StrictMode><MemoryRouter initialEntries={['/learning-path']}><App session={s}/></MemoryRouter></StrictMode>);return s;}
const posts = (f:ReturnType<typeof backend>['fetcher']) => f.mock.calls.filter(([,init])=>init?.method==='POST');

it('shows a local study guide with separately revealed practice and reassessment solutions', async () => {
  const testBackend = backend();
  testBackend.plan.items[0].topic_name = 'Ratios';
  mount();
  await userEvent.click(await screen.findByText('Learn this topic', { selector: 'summary' }));
  expect(screen.getByRole('heading', { name: 'Ratio and Proportion study guide' })).toBeVisible();
  expect(screen.getByRole('heading', { name: 'Worked example' })).toBeVisible();
  expect(screen.getByRole('heading', { name: 'Guided practice (ungraded)' })).toBeVisible();
  expect(screen.getByRole('heading', { name: 'Independent self-check (ungraded)' })).toBeVisible();
  expect(screen.getByText(/Inverse proportion\. Each product is 60/)).not.toBeVisible();
  await userEvent.click(screen.getAllByText('Show solution', { selector: 'summary' })[1]);
  expect(screen.getByText(/Inverse proportion\. Each product is 60/)).toBeVisible();
});

it('shows no-path benchmark guidance and performs no writes on read', async()=>{
  const b=backend({noPath:true}); mount();
  expect(await screen.findByRole('link',{name:'Go to assessments'})).toHaveAttribute('href','/assessments');
  expect(posts(b.fetcher)).toHaveLength(0);
});
it('explains practice versus benchmark updates and refreshes the saved path with reads only',async()=>{
  const b=backend();mount();
  await screen.findByRole('button',{name:'Start practice'});
  const refresh=screen.getByRole('button',{name:'Refresh path'});
  expect(refresh).toHaveAccessibleDescription('Refresh path reloads your saved path; it does not generate new recommendations.');
  expect(screen.getByText(/Completing path practice updates topic evidence and completion progress/)).toHaveTextContent('Submit a new benchmark to regenerate recommendations and your learning path.');
  const reads=b.fetcher.mock.calls.filter(([url])=>url==='/api/adaptive/learning-path').length;
  await userEvent.click(refresh);
  await waitFor(()=>expect(b.fetcher.mock.calls.filter(([url])=>url==='/api/adaptive/learning-path').length).toBeGreaterThan(reads));
  expect(posts(b.fetcher)).toHaveLength(0);
});
it('shows retired empty focus without first-use or mastery claims and only reads', async()=>{
  const b=backend();
  const fallback=b.fetcher.getMockImplementation()!;
  b.fetcher.mockImplementation(async(input,init)=>String(input)==='/api/adaptive/learning-path' ?
    json({detail:'No current recommended focus. Saved results remain available; this does not establish proficiency across all topics.'},404):fallback(input,init));
  mount();
  expect(await screen.findByRole('heading',{name:'No current recommended focus'})).toBeVisible();
  expect(screen.getByText(/does not establish proficiency across all topics/)).toBeVisible();
  expect(screen.getByRole('link',{name:'View assessments and saved results'})).toHaveAttribute('href','/assessments');
  expect(screen.queryByRole('heading',{name:'Build your first path'})).not.toBeInTheDocument();
  expect(screen.queryByRole('button',{name:'Start practice'})).not.toBeInTheDocument();
  expect(posts(b.fetcher)).toHaveLength(0);
});
it('starts, retains answers and position on navigation, resumes, completes and reviews persisted results',async()=>{
  const b=backend();mount();
  await userEvent.click(await screen.findByRole('button',{name:'Start practice'}));
  expect(await screen.findByRole('heading',{name:'Practice',level:1})).toBeVisible();
  expect(screen.getByText(/Completing this practice updates topic evidence and path completion progress/)).toBeVisible();
  expect(screen.getByRole('button',{name:'Submit practice'})).toBeDisabled();
  await userEvent.click(screen.getByRole('radio',{name:/Option 1/}));
  await userEvent.click(screen.getByRole('button',{name:'Next question'}));
  await userEvent.click(screen.getByRole('link',{name:'Return to learning path'}));
  await userEvent.click(await screen.findByRole('button',{name:'Resume practice'}));
  expect(await screen.findByRole('heading',{name:'Question 2 of 2'})).toBeVisible();
  expect(screen.getByText(/1 answered.*1 unanswered/)).toBeVisible();
  await userEvent.click(screen.getByRole('radio',{name:/Option 1/}));
  await userEvent.click(screen.getByRole('button',{name:'Submit practice'}));
  expect(await screen.findByRole('heading',{name:'Learning-path practice result · attempt 8'})).toBeVisible();
  expect(screen.getByText(/This practice updated topic evidence and path completion progress/)).toHaveTextContent('Submit a new benchmark to regenerate recommendations and your learning path.');
  await userEvent.click(screen.getByRole('link',{name:'Return to learning path'}));
  expect(await screen.findByText('1 / 1 activities complete')).toBeVisible();
  await userEvent.click(screen.getByRole('button',{name:'Review result'}));
  expect(await screen.findByRole('heading',{name:'Learning-path practice result · attempt 8'})).toBeVisible();
  expect(posts(b.fetcher)).toHaveLength(2);
});
it('refreshes persisted state after uncertain start before offering Resume without repeating writes',async()=>{
  const b=backend({startLost:true}); mount();
  await userEvent.click(await screen.findByRole('button',{name:'Start practice'}));
  await screen.findByText(/Refresh the learning path before another action/);
  expect(screen.getByRole('button',{name:'Start practice'})).toBeDisabled();
  await userEvent.click(screen.getByRole('button',{name:'Refresh path'}));
  await userEvent.click(await screen.findByRole('button',{name:'Resume practice'}));
  expect(await screen.findByRole('heading',{name:'Question 1 of 2'})).toBeVisible();
  expect(posts(b.fetcher)).toHaveLength(1);
});
it('deduplicates repeated topics per render and renders safe external links',async()=>{
  const b=backend({repeated:true});mount();
  await screen.findAllByRole('button',{name:'Start practice'});
  await waitFor(()=>expect(b.fetcher.mock.calls.filter(([url])=>url==='/api/topics/1/resources')).toHaveLength(1));
  const disclosures=screen.getAllByText('Learn this topic'); await userEvent.click(disclosures[0]);
  const a=screen.getAllByRole('link',{name:/Python tutorial/})[0];
  expect(a).toHaveAttribute('target','_blank'); expect(a).toHaveAttribute('rel','noopener noreferrer');
  expect(posts(b.fetcher)).toHaveLength(0);
});
it.each([{emptyLinks:true},{linkError:true}])('distinguishes empty links from request failure: %j',async options=>{
  backend(options);mount();await userEvent.click((await screen.findAllByText('Learn this topic'))[0]);
  expect(await screen.findByText(options.emptyLinks?'No curated links for this topic yet.':/Learning links could not be loaded/)).toBeVisible();
});
it.each([{unavailable:true},{unsupported:true}])('does not offer unavailable activity launch: %j',async options=>{
  backend(options);mount();await screen.findByRole('heading',{name:'Loops'});
  expect(screen.queryByRole('button',{name:'Start practice'})).not.toBeInTheDocument();
});
it('validates persisted activity states and refuses unsafe resource URLs',()=>{
  expect(()=>learningPath({...path(),items:[{...item,practice_state:'in_progress'}]})).toThrow();
  expect(()=>learningLinks([{...link,url:'javascript:alert(1)'}])).toThrow();
  expect(()=>learningLinks([{...link,url:'https://user:secret@example.test'}])).toThrow();
});
it('restores practice after session loss using only safe retrieval and requires all answers',async()=>{
  const s=session(); const w=new AssessmentWorkspace(s,1);vi.spyOn(s,'attempt').mockResolvedValue(safe);
  const submit=vi.spyOn(s,'submitAssessment'); await w.resume(8);
  expect(w.getSnapshot().drafts[8]).toMatchObject({practiceItemId:19,answers:{},position:0});
  expect(w.getSnapshot().drafts[8].message).toContain('not retained');
  await w.submit(8);expect(submit).not.toHaveBeenCalled();
});
it.each([404,409])('rejects missing/foreign or superseded practice: %i',async code=>{
  const s=session();const w=new AssessmentWorkspace(s,1);vi.spyOn(s,'attempt').mockRejectedValue(new ApiError(code,'Unavailable or superseded'));
  expect(await w.practice({...item,practice_state:'in_progress',attempt_id:8})).toBe(false);
  expect(w.getSnapshot().drafts).toEqual({});
});
it('guards duplicate launch and rejects mismatched safe content',async()=>{
  const s=session();const w=new AssessmentWorkspace(s,1);let resolve!:(v:typeof safe)=>void;
  const start=vi.spyOn(s,'startPractice').mockImplementation(()=>new Promise(r=>{resolve=r;}));
  vi.spyOn(s,'attempt').mockResolvedValue({...safe,learning_path_item_id:99});
  const pending=w.practice(item);expect(await w.practice(item)).toBe(false);resolve(safe);await pending;
  expect(start).toHaveBeenCalledOnce();expect(w.getSnapshot().drafts).toEqual({});expect(w.getSnapshot().uncertainPractice).toBe(19);
});
it('retains a frozen practice payload and ignores late responses after student change',async()=>{
  const s=session();const w=new AssessmentWorkspace(s,1);vi.spyOn(s,'attempt').mockResolvedValue(safe);await w.resume(8);
  w.answer(8,11,questions[0].options[0]);w.answer(8,22,questions[1].options[0]);
  const send=vi.spyOn(s,'submitAssessment').mockRejectedValueOnce(new ApiError(0,'lost')).mockResolvedValue(practiceResult);vi.spyOn(s,'result').mockRejectedValue(new ApiError(409,'incomplete'));
  await w.submit(8); const payload=w.getSnapshot().drafts[8].pending;w.answer(8,11,null);await w.practice({...item,practice_state:'in_progress',attempt_id:8});
  expect(w.getSnapshot().drafts[8].pending).toBe(payload);expect(Object.isFrozen(payload)).toBe(true);
  await Promise.all([w.retry(8),w.retry(8)]);
  expect(send).toHaveBeenCalledTimes(2);expect(send.mock.calls[1][1]).toBe(payload);
  expect(w.getSnapshot().result?.score).toBe(100);expect(w.getSnapshot().resultPractice).toBe(true);
  s.logout();s.authenticate('other-student',3600);expect(w.getSnapshot().drafts).toEqual({});
});
it('protects direct path access and allowlists its sign-in return destination',async()=>{
  const fetcher=vi.spyOn(globalThis,'fetch');const s=new StudentSession();sessions.push(s);
  render(<MemoryRouter initialEntries={['/learning-path']}><App session={s}/></MemoryRouter>);
  expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeVisible();
  expect(fetcher).not.toHaveBeenCalled();
  expect(safeDestination('/learning-path')).toBe('/learning-path');
  expect(safeDestination('/learning-path?redirect=https://evil.test')).toBe('/dashboard');
});
it('distinguishes a missing active path after evidence from first-use guidance',async()=>{
  const s=session();vi.spyOn(s,'learningPath').mockRejectedValue(new ApiError(404,'missing'));
  vi.spyOn(s,'profile').mockResolvedValue(student);
  vi.spyOn(s,'history').mockResolvedValue([{attempt_id:8,assessment_id:3,assessment_title:'Saved benchmark',score:50,answered_questions:1,completed_at:result.completed_at}]);
  render(<MemoryRouter initialEntries={['/learning-path']}><App session={s}/></MemoryRouter>);
  expect(await screen.findByRole('alert')).toHaveTextContent('Your benchmark is saved, but no active path is available');
  expect(screen.queryByRole('heading',{name:'Build your first path'})).not.toBeInTheDocument();
});
it.each([503,401])('handles path backend failure or expired credentials: %i',async code=>{
  const s=session();vi.spyOn(s,'profile').mockResolvedValue(student);
  vi.spyOn(globalThis,'fetch').mockResolvedValue(json({},code));
  render(<MemoryRouter initialEntries={['/learning-path']}><App session={s}/></MemoryRouter>);
  if (code===401) {
    expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeVisible();
    expect(screen.getByText(/Your session expired/)).toBeVisible();
  } else expect(await screen.findByRole('alert')).toHaveTextContent('temporarily unavailable');
});
it('labels practice result retrieval from history using the owned attempt contract',async()=>{
  const s=session();const w=new AssessmentWorkspace(s,1);
  vi.spyOn(s,'attempt').mockResolvedValue({...safe,status:'completed',completed_at:result.completed_at,result_attempt_id:8});
  vi.spyOn(s,'result').mockResolvedValue(result);await w.review(8);
  expect(w.getSnapshot().resultPractice).toBe(true);
});
it('drops late learning-path responses after logout instead of rendering another student path',async()=>{
  const s=session();vi.spyOn(s,'profile').mockResolvedValue(student);let resolve!:(p:ReturnType<typeof path>)=>void;
  vi.spyOn(s,'learningPath').mockImplementation(()=>new Promise(r=>{resolve=r;}));
  render(<MemoryRouter initialEntries={['/learning-path']}><App session={s}/></MemoryRouter>);
  await screen.findByText('Loading your learning path…');
  await waitFor(()=>expect(typeof resolve).toBe('function'));
  await act(async()=>{s.logout();resolve(path());});
  expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeVisible();
  expect(screen.queryByRole('heading',{name:'Your focused plan'})).not.toBeInTheDocument();
});
it('keeps a launched draft without forcing navigation back after the student leaves',async()=>{
  backend(); const s=session(); let resolve!:(v:typeof safe)=>void;
  vi.spyOn(s,'startPractice').mockImplementation(()=>new Promise(r=>{resolve=r;}));
  render(<MemoryRouter initialEntries={['/learning-path']}><App session={s}/></MemoryRouter>);
  await userEvent.click(await screen.findByRole('button',{name:'Start practice'}));
  await userEvent.click(screen.getByRole('link',{name:'Dashboard'}));
  await act(async()=>{resolve(safe);});
  expect(await screen.findByRole('heading',{name:'Your preparation, at a glance'})).toBeVisible();
  await userEvent.click(screen.getByRole('link',{name:'Assessments'}));
  expect(await screen.findByRole('heading',{name:'Practice',level:1})).toBeVisible();
  expect(screen.getByRole('button',{name:/Attempt 8/})).toBeVisible();
});

it.each([false, true])('shows prerequisite evidence without treating completion as mastery (sufficient=%s)', async sufficient => {
  const b = backend(); b.plan.items[0].topic_name = 'Binary Search';
  const fallback = b.fetcher.getMockImplementation()!;
  b.fetcher.mockImplementation(async (input, init) => {
    if (String(input) === '/api/topics') return json([
      { id: 1, subject_id: 2, name: 'Binary Search', prerequisite_topic_id: 2 },
      { id: 2, subject_id: 2, name: 'Arrays', prerequisite_topic_id: null },
    ]);
    if (String(input) === '/api/adaptive/mastery') return json({ ...emptyMetrics, topics: [
      { topic_id: 2, topic_name: 'Arrays', mastery_score: sufficient ? 25 : null,
        mastery_level: sufficient ? 'Weak' : 'Insufficient Data', assessment_count: sufficient ? 2 : 1, is_sufficient: sufficient },
    ] });
    return fallback(input, init);
  });
  mount();
  expect(await screen.findByText(sufficient ? /Prerequisite: Arrays · Weak estimated mastery/ : /Prerequisite: Arrays · Insufficient evidence/)).toBeVisible();
  expect(screen.getByText(/Completing an activity alone does not establish prerequisite mastery/)).toBeVisible();
  expect(posts(b.fetcher)).toHaveLength(0);
});

it('retains local study and scored practice when prerequisite reads fail', async () => {
  const b = backend(); b.plan.items[0].topic_name = 'Binary Search';
  const fallback = b.fetcher.getMockImplementation()!;
  b.fetcher.mockImplementation(async (input, init) => String(input) === '/api/topics' ? json({}, 503) : fallback(input, init));
  mount();
  expect(await screen.findByText(/Prerequisite evidence unavailable/)).toBeVisible();
  expect(screen.getByRole('button', { name: 'Start practice' })).toBeEnabled();
  await userEvent.click(screen.getByText('Learn this topic', { selector: 'summary' }));
  expect(screen.getByRole('heading', { name: 'Binary Search study guide' })).toBeVisible();
  expect(screen.getByText(/These lesson exercises are ungraded self-checks/)).toBeVisible();
  expect(posts(b.fetcher)).toHaveLength(0);
});
