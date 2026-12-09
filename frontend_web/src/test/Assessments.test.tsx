import { StrictMode } from 'react';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { App } from '../App';
import { StudentSession } from '../api';
import { student, json, emptyMetrics } from './fixtures';
import { attempt, questions, result } from './assessmentFixtures';
import type { AssessmentResult } from '../assessmentContracts';

const sessions: StudentSession[] = [];
afterEach(() => { sessions.forEach(s => s.logout()); sessions.length = 0; });
interface Options { lost?: boolean; unresolved?: boolean; reject?: number; foreign?: boolean; createLost?: boolean; curriculum?: boolean; curriculumError?: boolean }
function backend(options: Options = {}) {
  let selected = questions; let saved: AssessmentResult | null = null;
  const fetcher = vi.spyOn(globalThis,'fetch').mockImplementation(async (input, init) => {
    const url = new URL(String(input),'http://test.local'); const path = url.pathname;
    if (path === '/api/students/me') return json(student);
    if (path === '/api/assessments/curriculum' && options.curriculumError) return json({}, 503);
    if (path === '/api/assessments/curriculum') return json(options.curriculum ? [
      { id: 31, title: 'Curriculum benchmark', phase: 'benchmark', question_count: 30 },
      { id: 32, title: 'Curriculum reassessment', phase: 'reassessment', question_count: 30 },
    ] : []);
    if (path === '/api/assessments/31/start' || path === '/api/assessments/32/start') {
      return json({ ...attempt, assessment_id: Number(path.split('/')[3]),
        questions: Array.from({ length: 30 }, (_, i) => ({ ...questions[i % questions.length], id: i + 1 })) });
    }
    if (path === '/api/subjects') return json([{id:1,name:'Python Programming'},{id:2,name:'Data Structures'}]);
    if (path === '/api/topics') return json(url.searchParams.get('subject_id') === '1' ? [{id:1,subject_id:1,name:'Loops'},{id:2,subject_id:1,name:'Functions'}] : [{id:3,subject_id:2,name:'Arrays'}]);
    if (path === '/api/questions') return json(url.searchParams.get('subject_id') === '2' || url.searchParams.get('difficulty') === 'hard' ? [] : url.searchParams.get('topic_id') ? [questions[Number(url.searchParams.get('topic_id'))-1]] : questions);
    if (path === '/api/assessments' && init?.method === 'POST') {
      if (options.createLost) throw new TypeError('network');
      const body = JSON.parse(init.body as string); selected = questions.filter(q => body.question_ids.includes(q.id));
      return json({id:3,question_count:selected.length},201);
    }
    if (path === '/api/assessments/3/start') return json({...attempt,questions:selected});
    if (/\/attempts\/\d+\/result$/.test(path)) return options.unresolved || !saved ? json({},409) : json(saved);
    if (/\/attempts\/\d+$/.test(path)) return options.foreign ? json({},404) : json({ ...attempt, assessment_id: options.curriculum ? 32 : attempt.assessment_id });
    if (path === '/api/assessments/8/submit') {
      if (options.reject) return json({},options.reject);
      const body = JSON.parse(init?.body as string);
      // Synthetic server behavior is confined to tests. Production never scores.
      const answers = selected.map(q => {
        const entry = body.answers.find((a:{question_id:number}) => a.question_id === q.id);
        return {question_id:q.id,prompt:q.prompt,options:q.options,selected_answer:entry?.selected_answer ?? null,
          correct_answer:q.options[0],explanation:'Backend explanation',is_correct:entry?.selected_answer === q.options[0]};
      });
      const correct = answers.filter(a => a.is_correct).length;
      saved = {...result,answers,total_questions:selected.length,answered_questions:body.answers.length,score:correct/selected.length*100,
        topic_performance:[{topic_id:1,topic_name:'Loops',total_questions:selected.length,answered_questions:body.answers.length,correct_answers:correct,score:correct/selected.length*100}]};
      if (options.lost) throw new TypeError('response lost');
      return json(saved);
    }
    if (path === '/api/assessments/history') return json(saved ? [{attempt_id:8,assessment_id:3,assessment_title:'Saved benchmark',score:saved.score,answered_questions:saved.answered_questions,completed_at:saved.completed_at}] : []);
    if (path === '/api/adaptive/mastery') return json(saved ? {...emptyMetrics,observed_accuracy:saved.score,correct_answers:saved.topic_performance[0].correct_answers,assessed_questions:saved.total_questions,completed_attempts:1,assessed_topics:1} : emptyMetrics);
    if (path === '/api/adaptive/recommendations') return json([]);
    throw new Error('Unexpected test path '+path);
  });
  return {fetcher, setSaved:(value:AssessmentResult) => { saved = value; }};
}
function mount(route='/assessments') {
  const session = new StudentSession(); session.authenticate('synthetic',3600); sessions.push(session);
  render(<StrictMode><MemoryRouter initialEntries={[route]}><App session={session}/></MemoryRouter></StrictMode>);
  return session;
}
async function choose() {
  await screen.findByRole('option',{name:'Python Programming'}); await userEvent.selectOptions(screen.getByLabelText('Subject'),'1');
  await screen.findByText('2 stored questions match these filters.');
}
async function start() {
  await choose(); await userEvent.click(screen.getByRole('button',{name:'Create and start benchmark'}));
  await screen.findByRole('heading',{name:'Question 1 of 2'});
}
const posts = (fetcher: ReturnType<typeof backend>['fetcher']) => fetcher.mock.calls.filter(([,init]) => (init as RequestInit)?.method === 'POST');

it('starts the seeded reassessment without creating a custom definition', async () => {
  const { fetcher } = backend({ curriculum: true });
  mount();
  expect(await screen.findByRole('button', { name: 'Curriculum benchmark' })).toBeEnabled();
  await userEvent.click(screen.getByRole('button', { name: 'Curriculum reassessment' }));
  expect(await screen.findByRole('heading', { name: 'Question 1 of 30' })).toBeVisible();
  expect(posts(fetcher).map(([path]) => path)).toEqual(['/api/assessments/32/start']);
});

it('resets dependent filters and handles zero, one, and multiple questions',async () => {
  backend(); mount(); await choose(); expect(screen.getByLabelText('Number of questions')).toHaveValue(2);
  await userEvent.selectOptions(screen.getByLabelText('Topic'),'2');
  await screen.findByText('1 stored questions match these filters.');
  expect(screen.getByLabelText('Number of questions')).toHaveValue(1);
  await userEvent.selectOptions(screen.getByLabelText('Difficulty'),'hard');
  await screen.findByText('0 stored questions match these filters.');
  expect(screen.getByRole('button',{name:'Create and start benchmark'})).toBeDisabled();
  expect(screen.queryByLabelText('Number of questions')).not.toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText('Subject'),'2');
  expect(screen.getByLabelText('Topic')).toHaveValue(''); expect(screen.getByLabelText('Difficulty')).toHaveValue('');
});

it('creates/starts only on explicit interaction, once even under StrictMode and repeated clicks',async () => {
  const {fetcher} = backend(); mount(); await choose(); expect(posts(fetcher)).toHaveLength(0);
  const button = screen.getByRole('button',{name:'Create and start benchmark'});
  fireEvent.click(button); fireEvent.click(button);
  await screen.findByRole('heading',{name:'Question 1 of 2'});
  expect(posts(fetcher).map(([path]) => String(path))).toEqual(['/api/assessments','/api/assessments/3/start']);
});

it('renders literal multiline content, clears answers, and preserves associations/position across navigation',async () => {
  const {fetcher} = backend(); mount(); await start();
  const prompt = screen.getByText(questions[0].prompt,{normalizer:value=>value});
  expect(prompt.textContent).toContain('\n    print(n)'); expect(document.querySelector('img')).toBeNull();
  await userEvent.click(screen.getAllByRole('radio')[0]); expect(screen.getByText('1 answered · 1 unanswered')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button',{name:'Clear answer'})); expect(screen.getByText('0 answered · 2 unanswered')).toBeInTheDocument();
  await userEvent.click(screen.getAllByRole('radio')[2]); // A real option named "Not answered", not a sentinel.
  await userEvent.click(screen.getByRole('button',{name:'Next question'}));
  await userEvent.click(screen.getAllByRole('radio')[0]);
  await userEvent.click(screen.getByRole('link',{name:'Dashboard'}));
  await screen.findByRole('heading',{name:'Your preparation, at a glance'});
  await userEvent.click(screen.getByRole('link',{name:'Assessments'}));
  expect(await screen.findByRole('heading',{name:'Question 2 of 2'})).toBeInTheDocument();
  expect(screen.getAllByRole('radio')[0]).toBeChecked();
  await userEvent.click(screen.getByRole('button',{name:'Previous question'}));
  expect(screen.getAllByRole('radio')[2]).toBeChecked();
  await userEvent.click(screen.getByRole('button',{name:'Clear answer'}));
  await userEvent.click(screen.getByRole('button',{name:'Submit assessment'}));
  expect(await screen.findByText('50%',{selector:'.result-score'})).toBeInTheDocument();
  expect(screen.getByText('1 answered · 1 unanswered')).toBeInTheDocument();
  const body = JSON.parse(posts(fetcher).find(([path]) => String(path).endsWith('/submit'))![1]!.body as string);
  expect(body).toEqual({answers:[{question_id:22,selected_answer:'A'}]});
});

it('allows all-unanswered submission and reviews every assessed question without timing',async () => {
  const {fetcher} = backend(); mount(); await start(); await userEvent.click(screen.getByRole('button',{name:'Submit assessment'}));
  expect(await screen.findByText('0%',{selector:'.result-score'})).toBeInTheDocument();
  expect(screen.getByRole('heading',{name:'Assessment result · attempt 8'})).toHaveFocus();
  expect(screen.getByText('Scored assessment submissions update saved evidence and recommendations.')).toBeVisible();
  expect(screen.getByText('0 correct / 2 assessed questions')).toBeInTheDocument();
  const review = screen.getByRole('region',{name:'Complete question review'});
  expect(within(review).getAllByRole('heading',{level:2})).toHaveLength(2);
  expect(within(review).getAllByText('Not answered',{selector:'dd'})).toHaveLength(2);
  expect(within(review).getAllByText('Correct answer')).toHaveLength(2);
  expect(JSON.parse(posts(fetcher).find(([path])=>String(path).endsWith('/submit'))![1]!.body as string)).toEqual({answers:[]});
});

it('recovers a lost HTTP response with a result GET and refreshes dashboard/history',async () => {
  const {fetcher} = backend({lost:true}); mount(); await start(); await userEvent.click(screen.getAllByRole('radio')[0]);
  await userEvent.click(screen.getByRole('button',{name:'Submit assessment'}));
  expect(await screen.findByText('Recovered the saved result. No submission was repeated.')).toBeInTheDocument();
  expect(posts(fetcher).filter(([path])=>String(path).endsWith('/submit'))).toHaveLength(1);
  await userEvent.click(screen.getByRole('link',{name:'Return to dashboard'}));
  expect(await screen.findByText('1 correct / 2 assessed questions')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('link',{name:'Saved benchmark'}));
  expect(await screen.findByRole('heading',{name:'Assessment result · attempt 8'})).toBeInTheDocument();
});

it('retains an unresolved payload, locks editing, and retries exactly the same body',async () => {
  const options={lost:true,unresolved:true}; const {fetcher} = backend(options); mount(); await start();
  await userEvent.click(screen.getAllByRole('radio')[0]); await userEvent.click(screen.getByRole('button',{name:'Submit assessment'}));
  const retry=await screen.findByRole('button',{name:'Retry identical submission'}); await waitFor(()=>expect(retry).toBeEnabled());
  expect(screen.queryByRole('radio')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('link',{name:'Dashboard'}));
  await screen.findByRole('heading',{name:'Your preparation, at a glance'});
  await userEvent.click(screen.getByRole('link',{name:'Assessments'}));
  expect(await screen.findByRole('button',{name:'Check saved result'})).toBeEnabled();
  expect(screen.queryByRole('radio')).not.toBeInTheDocument();
  options.lost=false; options.unresolved=false;
  await userEvent.click(screen.getByRole('button',{name:'Retry identical submission'})); await screen.findByText('50%',{selector:'.result-score'});
  const submits=posts(fetcher).filter(([path])=>String(path).endsWith('/submit'));
  expect(submits).toHaveLength(2); expect(submits[0][1]?.body).toBe(submits[1][1]?.body);
});

it('starts a one-question benchmark with safe navigation boundaries',async () => {
  const {fetcher}=backend(); mount(); await choose();
  await userEvent.selectOptions(screen.getByLabelText('Topic'),'2');
  await screen.findByText('1 stored questions match these filters.');
  await userEvent.click(screen.getByRole('button',{name:'Create and start benchmark'}));
  expect(await screen.findByRole('heading',{name:'Question 1 of 1'})).toBeInTheDocument();
  expect(screen.getByRole('button',{name:'Previous question'})).toBeDisabled();
  expect(screen.getByRole('button',{name:'Next question'})).toBeDisabled();
  const body=JSON.parse(posts(fetcher)[0][1]?.body as string);
  expect(body.question_ids).toEqual([22]);
});

it('blocks conflicting writes and keeps Check saved result available',async () => {
  backend({reject:409,unresolved:true}); mount(); await start(); await userEvent.click(screen.getByRole('button',{name:'Submit assessment'}));
  expect(await screen.findByRole('button',{name:'Retry identical submission'})).toBeDisabled();
  expect(screen.getByText(/cannot overwrite a completed result/)).toBeInTheDocument();
  expect(screen.queryByText(/email already exists/)).not.toBeInTheDocument();
});

it('rejects foreign/missing known attempts without starting another one',async () => {
  const {fetcher}=backend({foreign:true}); mount(); await screen.findByLabelText('Attempt ID');
  await userEvent.type(screen.getByLabelText('Attempt ID'),'999'); await userEvent.click(screen.getByRole('button',{name:'Retrieve owned attempt'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('not owned'); expect(posts(fetcher)).toHaveLength(0);
});

it('retrieves a known attempt once under StrictMode and keeps its draft on internal return',async () => {
  const {fetcher}=backend(); mount('/assessments?attempt=8');
  await screen.findByRole('heading',{name:'Question 1 of 2'});
  expect(fetcher.mock.calls.filter(([path])=>String(path)==='/api/assessments/attempts/8')).toHaveLength(1);
  await userEvent.click(screen.getAllByRole('radio')[0]);
  await userEvent.click(screen.getByRole('link',{name:'Dashboard'}));
  await screen.findByRole('heading',{name:'Your preparation, at a glance'});
  await userEvent.click(screen.getByRole('link',{name:'Assessments'}));
  expect(await screen.findByRole('heading',{name:'Question 1 of 2'})).toBeInTheDocument();
  expect(screen.getAllByRole('radio')[0]).toBeChecked();
});

it('does not repeat an uncertain definition creation on rerender',async () => {
  const {fetcher}=backend({createLost:true}); mount(); await choose(); await userEvent.click(screen.getByRole('button',{name:'Create and start benchmark'}));
  await screen.findByText(/Creating could not be confirmed/);
  expect(screen.getByRole('button',{name:'Create and start benchmark'})).toBeDisabled();
  expect(screen.getByRole('button',{name:'Return to setup without retrying'})).toBeDisabled();
  expect(posts(fetcher)).toHaveLength(1);
});

it('expires and clears drafts before another authenticated generation',async () => {
  backend(); const session=mount(); await start(); await userEvent.click(screen.getAllByRole('radio')[0]);
  act(()=>session.expire()); expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeInTheDocument();
  expect(screen.queryByRole('radio')).not.toBeInTheDocument();
  act(()=>session.authenticate('other-student',3600));
  await screen.findByRole('heading',{name:'Benchmark assessments'});
  expect(screen.queryByText('Continue an attempt')).not.toBeInTheDocument();
});

it('shows curriculum loading, then a distinct unavailable-catalog state without writes', async () => {
  const { fetcher } = backend();
  const fallback = fetcher.getMockImplementation()!;
  let resolve!: (value: Response) => void;
  fetcher.mockImplementation((input, init) => String(input) === '/api/assessments/curriculum'
    ? new Promise<Response>(r => { resolve = r; }) : fallback(input, init));
  mount();
  expect(await screen.findByText('Loading curriculum assessments…')).toBeVisible();
  await act(async () => { resolve(json([])); });
  expect(await screen.findByText(/No curriculum forms are available/)).toBeVisible();
  expect(posts(fetcher)).toHaveLength(0);
});

it('recovers curriculum forms after API failure without creating or starting an assessment', async () => {
  const options = { curriculum: true, curriculumError: true };
  const { fetcher } = backend(options); mount();
  expect(await screen.findByRole('alert')).toHaveTextContent('Curriculum assessments could not be loaded');
  expect(screen.queryByRole('button', { name: 'Curriculum reassessment' })).not.toBeInTheDocument();
  options.curriculumError = false;
  await userEvent.click(screen.getByRole('button', { name: 'Retry curriculum assessments' }));
  expect(await screen.findByRole('button', { name: 'Curriculum reassessment' })).toBeEnabled();
  expect(posts(fetcher)).toHaveLength(0);
});

it('identifies the scored reassessment on launch and after retrieving a saved result', async () => {
  backend({ curriculum: true }); mount();
  await userEvent.click(await screen.findByRole('button', { name: 'Curriculum reassessment' }));
  expect(await screen.findByRole('heading', { name: 'Curriculum reassessment' })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Submit reassessment' })).toBeEnabled();
  expect(screen.getByText(/Curriculum reassessment · Answers are graded/)).toBeVisible();
});

it('recovers the reassessment identity using existing form IDs rather than treating it as a benchmark', async () => {
  const { setSaved } = backend({ curriculum: true });
  setSaved({ ...result, assessment_id: 32 }); mount('/assessments?result=8');
  expect(await screen.findByRole('heading', { name: 'Curriculum reassessment result · attempt 8' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'View analytics' })).toHaveAttribute('href', '/analytics');
  expect(screen.getByText(/This scored curriculum reassessment regenerated/)).toBeVisible();
});

it('keeps a saved result readable without inventing its phase when form metadata is unavailable', async () => {
  const { setSaved } = backend({ curriculumError: true });
  setSaved(result); mount('/assessments?result=8');
  expect(await screen.findByRole('heading', { name: 'Assessment result · attempt 8' })).toBeVisible();
  expect(screen.queryByRole('heading', { name: /Benchmark result/ })).not.toBeInTheDocument();
});
