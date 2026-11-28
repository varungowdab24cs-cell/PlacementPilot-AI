import { StrictMode } from 'react';
import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { App } from '../App';
import { ApiError, StudentSession, safeDestination } from '../api';
import { CodingWorkspace } from '../codingWorkspace';
import { codingProblems, codingStats, type CodingProblem, type CodingRecord } from '../codingContracts';
import { student, json, emptyMetrics } from './fixtures';

const problem:CodingProblem={id:21,title:'Synthetic array problem',platform:'leetcode',topic_id:3,topic_name:'Arrays',subject_id:2,subject_name:'Data Structures',difficulty:'easy',official_url:'https://leetcode.com/problems/two-sum/',description:'Literal <img src=x onerror=alert(1)> text',difficulty_source:'platform_label',platform_difficulty:'Easy',verification_status:'statement_reviewed',verified_on:'2026-11-25',recommendation_reason:'Backend introductory recommendation.',preferred_difficulty:'easy',coverage_fallback:false,self_reported_solved:false};
const chef:CodingProblem={...problem,id:22,title:'Synthetic Chef problem',platform:'codechef',subject_id:3,subject_name:'Other Subject',topic_id:4,difficulty:'medium',official_url:'https://www.codechef.com/problems/FLOW001',difficulty_source:'editorial',platform_difficulty:null,verification_status:'title_only_js_required',recommendation_reason:'Backend coverage fallback; retain this reason.',coverage_fallback:true,self_reported_solved:true};
const record:CodingRecord={id:7,resource_id:21,topic_id:3,outcome:'attempted',solving_time_seconds:null,completion_source:'self_reported',verified:false,created_at:'2026-11-26T12:00:00Z'};
const sessions:StudentSession[]=[];
afterEach(()=>{sessions.forEach(s=>s.logout());sessions.length=0;});
function session(){const s=new StudentSession();s.authenticate('synthetic',3600);sessions.push(s);return s;}
function mount(s=session(),route='/coding-practice'){render(<StrictMode><MemoryRouter initialEntries={[route]}><App session={s}/></MemoryRouter></StrictMode>);return s;}
function backend(options:{empty?:boolean;readFailure?:boolean;postFailure?:number|'lost'|'malformed';history?:CodingRecord[];hard?:boolean}={}){
  const records=[...(options.history||[])];const catalog=options.empty?[]:[problem,chef,...(options.hard?[{...problem,id:23,title:'Synthetic Hard array problem',difficulty:'hard' as const,platform_difficulty:'Hard'}]:[])];
  const fetcher=vi.spyOn(globalThis,'fetch').mockImplementation(async(input,init)=>{
    const u=new URL(String(input),'http://test.local');const p=u.pathname;
    if(p==='/api/students/me')return json(student);
    if(p==='/api/dsa/problems')return json(catalog);
    if(p==='/api/dsa/problems/21')return json(problem);
    if(p==='/api/dsa/problems/recommendations'){
      return json(catalog.filter(r=>(!u.searchParams.get('platform')||r.platform===u.searchParams.get('platform'))&&(!u.searchParams.get('topic_id')||r.topic_id===Number(u.searchParams.get('topic_id')))&&(!u.searchParams.get('difficulty')||r.difficulty===u.searchParams.get('difficulty'))));
    }
    if(p==='/api/dsa/practice/history')return options.readFailure?json({},503):json(records);
    if(p==='/api/dsa/practice/stats')return options.readFailure?json({},503):json({attempted:records.filter(r=>r.outcome==='attempted').length,solved:records.filter(r=>r.outcome==='solved').length,need_help:0,skipped:0,self_reported_count:records.length,verified_count:0,average_solving_time_seconds:records.length?records[0].solving_time_seconds:null});
    if(p==='/api/dsa/problems/21/attempts'){
      if(typeof options.postFailure==='number')return json({},options.postFailure);
      const saved={...record,...JSON.parse(init?.body as string)};records.push(saved);
      if(options.postFailure==='lost')throw new TypeError('lost response');
      return options.postFailure==='malformed'?json({id:7},201):json(saved,201);
    }
    if(p==='/api/adaptive/mastery')return json(emptyMetrics);
    if(p==='/api/adaptive/recommendations'||p==='/api/assessments/history')return json([]);
    throw new Error('Unexpected '+p);
  });return {fetcher,records};
}
const reports=(f:ReturnType<typeof backend>['fetcher'])=>f.mock.calls.filter(([,i])=>i?.method==='POST');
async function card(){return screen.findByRole('article',{name:problem.title});}

it('keeps legacy Codeforces metadata in owned history but out of discovery and report forms',async()=>{
  const legacy:CodingProblem={...problem,id:99,platform:'codeforces',title:'Historical Codeforces task',topic_id:99,topic_name:'Retired topic',official_url:'https://codeforces.com/problemset/problem/1/A'};
  const saved:CodingRecord={...record,id:99,resource_id:99,topic_id:99,outcome:'solved'};
  const b=backend({history:[saved]});const fallback=b.fetcher.getMockImplementation()!;
  b.fetcher.mockImplementation(async(input,init)=>{
    const p=new URL(String(input),'http://test.local').pathname;
    if(p==='/api/dsa/problems'||p==='/api/dsa/problems/recommendations')return json([legacy,problem,chef]);
    if(p==='/api/dsa/problems/99')return json(legacy);
    return fallback(input,init);
  });
  mount();await card();
  expect(await screen.findByText('Historical Codeforces task',{selector:'strong'})).toBeVisible();
  expect(screen.getByText(/Codeforces · Solved/)).toBeVisible();
  expect(screen.queryByRole('option',{name:'Codeforces'})).not.toBeInTheDocument();
  expect(screen.queryByRole('option',{name:/Retired topic/})).not.toBeInTheDocument();
  expect(screen.queryByRole('article',{name:legacy.title})).not.toBeInTheDocument();
  expect(screen.queryByLabelText(`Outcome for ${legacy.title}`)).not.toBeInTheDocument();
  expect(reports(b.fetcher)).toHaveLength(0);
});

it('reports incompatible filter resets when switching from LeetCode Hard to CodeChef',async()=>{
  const b=backend({hard:true});mount();await card();
  await userEvent.selectOptions(screen.getByLabelText('Platform'),'leetcode');
  await userEvent.selectOptions(screen.getByLabelText('Topic'),'3');
  await userEvent.selectOptions(screen.getByLabelText('Difficulty'),'hard');
  expect(await screen.findByRole('article',{name:'Synthetic Hard array problem'})).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText('Platform'),'codechef');
  expect(await screen.findByRole('article',{name:chef.title})).toBeVisible();
  expect(screen.getByLabelText('Topic')).toHaveValue('');
  expect(screen.getByLabelText('Difficulty')).toHaveValue('');
  expect(screen.getByText(/Topic reset to All topics/)).toHaveTextContent('Difficulty reset to Automatic');
  expect(screen.getByRole('option',{name:'Hard'})).toBeDisabled();
  expect(screen.getByRole('option',{name:'Data Structures / Arrays'})).toBeDisabled();
  expect(screen.queryByText(/No coding problems match/)).not.toBeInTheDocument();
  expect(reports(b.fetcher)).toHaveLength(0);
});

it('uses subject-qualified topics, supported platforms and automatic/explicit difficulty query contracts',async()=>{
  const b=backend();mount();await card();
  expect(screen.getByRole('option',{name:'Data Structures / Arrays'})).toBeInTheDocument();
  expect(screen.getByRole('option',{name:'Other Subject / Arrays'})).toBeInTheDocument();
  expect(screen.queryByRole('option',{name:'Codeforces'})).not.toBeInTheDocument();
  const first=b.fetcher.mock.calls.find(([u])=>String(u).includes('/recommendations?'))!;
  expect(String(first[0])).not.toContain('difficulty=');
  await userEvent.selectOptions(screen.getByLabelText('Platform'),'leetcode');
  await userEvent.selectOptions(screen.getByLabelText('Topic'),'3');
  expect(screen.getByRole('option',{name:'Hard'})).toBeDisabled();
  await userEvent.selectOptions(screen.getByLabelText('Difficulty'),'easy');
  await waitFor(()=>expect(String(b.fetcher.mock.calls.filter(([u])=>String(u).includes('/recommendations?')).at(-1)![0])).toContain('platform=leetcode&difficulty=easy&topic_id=3'));
  expect(reports(b.fetcher)).toHaveLength(0);
});
it('renders backend metadata, safe links and literal descriptions without recording an outcome',async()=>{
  const b=backend();mount();const c=await card();
  const a=within(c).getByRole('link',{name:/Open problem/});
  expect(a).toHaveAttribute('href',problem.official_url);expect(a).toHaveAttribute('rel','noopener noreferrer');expect(a).toHaveAttribute('target','_blank');
  expect(screen.getByText(chef.recommendation_reason!)).toBeVisible();
  expect(screen.getByText('Read the full problem statement on CodeChef.')).toBeVisible();
  expect(screen.queryByText(/Provisional CodeChef listing/)).not.toBeInTheDocument();
  const chefCard=screen.getByRole('article',{name:chef.title});
  expect(within(chefCard).getByText(/Page title checked; full statement not reviewed/)).not.toBeVisible();
  await userEvent.click(within(chefCard).getByText('Problem details'));
  expect(within(chefCard).getByText(/Page title checked; full statement not reviewed/)).toBeVisible();
  expect(screen.getByText(/Previously self-reported solved/)).toBeVisible();
  expect(screen.getByText(/Coverage fallback/)).toBeVisible();
  await userEvent.click(within(c).getByText('Problem details'));
  expect(within(c).getByText(problem.description!)).toBeVisible();expect(c.querySelector('img')).toBeNull();
  await userEvent.click(a);expect(reports(b.fetcher)).toHaveLength(0);
});
it('distinguishes empty catalog from restrictive filters and preserves named history',async()=>{
  backend({empty:true,history:[record]});mount();
  expect(await screen.findByText(/external coding catalog is empty/)).toBeVisible();
  expect(await screen.findByText(problem.title,{selector:'strong'})).toBeVisible();
  expect(screen.queryByText(/No coding problems match/)).not.toBeInTheDocument();
});
it('records an explicit self-reported outcome once and refreshes real history/statistics',async()=>{
  const b=backend();mount();const c=await card();
  await userEvent.selectOptions(within(c).getByLabelText(`Outcome for ${problem.title}`),'solved');
  await userEvent.type(within(c).getByLabelText(`Optional self-reported seconds for ${problem.title}`),'120');
  await userEvent.click(within(c).getByRole('button',{name:'Save outcome'}));
  expect(await screen.findByText(/Saved self-reported, unverified outcome/)).toBeVisible();
  await waitFor(()=>expect(screen.getByText(/1 unverified records/)).toBeVisible());
  expect(screen.getByText(/120s self-reported time/)).toBeVisible();
  expect(reports(b.fetcher)).toHaveLength(1);expect(JSON.parse(reports(b.fetcher)[0][1]!.body as string)).toEqual({outcome:'solved',solving_time_seconds:120});
  await userEvent.selectOptions(screen.getByLabelText('Platform'),'codechef');await screen.findByRole('article',{name:chef.title});
  expect(screen.getByText(problem.title,{selector:'strong'})).toBeVisible();
});
it.each(['lost','malformed'] as const)('preserves and pauses uncertain %s reports even after a matching history refresh',async postFailure=>{
  const b=backend({postFailure});mount();const c=await card();
  await userEvent.click(within(c).getByRole('button',{name:'Save outcome'}));
  await screen.findByRole('heading',{name:'Reports awaiting confirmation'});
  expect(within(c).getByRole('button',{name:'Save outcome'})).toBeDisabled();
  await userEvent.click(screen.getByRole('button',{name:'Refresh history and statistics'}));
  expect(await screen.findByText(/1 unverified records/)).toBeVisible();
  expect(within(c).getByRole('button',{name:'Save outcome'})).toBeDisabled();expect(reports(b.fetcher)).toHaveLength(1);
  expect(screen.getAllByText(/cannot prove delivery|cannot prove which request/).length).toBeGreaterThan(0);
});
it('retains form values after backend validation rejection',async()=>{
  const b=backend({postFailure:422});mount();const c=await card();
  await userEvent.selectOptions(within(c).getByLabelText(`Outcome for ${problem.title}`),'need_help');
  await userEvent.click(within(c).getByRole('button',{name:'Save outcome'}));
  expect(await screen.findByText(/report was rejected/)).toBeVisible();
  expect(within(c).getByLabelText(`Outcome for ${problem.title}`)).toHaveValue('need_help');
  expect(within(c).getByRole('button',{name:'Save outcome'})).toBeEnabled();expect(reports(b.fetcher)).toHaveLength(1);
});
it('does not fabricate zero statistics on read failure and retries reads without posts',async()=>{
  const b=backend({readFailure:true});mount();await card();
  expect(await screen.findByText(/Statistics unavailable/)).toBeVisible();
  expect(screen.queryByText('Solved records')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button',{name:'Refresh history and statistics'}));expect(reports(b.fetcher)).toHaveLength(0);
});
it('preserves per-problem draft values through internal navigation',async()=>{
  backend();mount();let c=await card();await userEvent.selectOptions(within(c).getByLabelText(`Outcome for ${problem.title}`),'skipped');
  await userEvent.type(within(c).getByLabelText(`Optional self-reported seconds for ${problem.title}`),'0');
  await userEvent.click(screen.getByRole('link',{name:'Dashboard'}));
  await screen.findByRole('heading',{name:'Your preparation, at a glance'});
  await userEvent.click(screen.getByRole('link',{name:'Coding practice'}));c=await card();
  expect(within(c).getByLabelText(`Outcome for ${problem.title}`)).toHaveValue('skipped');
  expect(within(c).getByLabelText(`Optional self-reported seconds for ${problem.title}`)).toHaveValue(0);
});
it('ignores a late recommendation response after filters change',async()=>{
  backend();const s=session();let resolve!:(v:CodingProblem[])=>void;
  vi.spyOn(s,'codingRecommendations').mockImplementation((filters)=>filters.platform==='codechef'?new Promise(r=>{resolve=r;}):Promise.resolve([problem]));
  mount(s);await card();await userEvent.selectOptions(screen.getByLabelText('Platform'),'codechef');
  await userEvent.selectOptions(screen.getByLabelText('Platform'),'leetcode');await card();
  await act(async()=>{resolve([chef]);});
  expect(screen.queryByRole('article',{name:chef.title})).not.toBeInTheDocument();expect(await card()).toBeVisible();
});
it('protects direct access and allowlists coding route return',async()=>{
  const f=vi.spyOn(globalThis,'fetch');const s=new StudentSession();sessions.push(s);mount(s);
  expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeVisible();expect(f).not.toHaveBeenCalled();
  expect(safeDestination('/coding-practice')).toBe('/coding-practice');expect(safeDestination('/coding-practice?next=https://bad.test')).toBe('/dashboard');
});
it('clears page data on expired credentials',async()=>{
  backend();const s=mount();await card();
  vi.spyOn(s,'codingCatalog').mockImplementation(async()=>{s.expire();throw new DOMException('cancelled','AbortError');});
  await userEvent.click(screen.getByRole('button',{name:'Refresh problems'}));
  expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeVisible();expect(screen.queryByRole('article')).not.toBeInTheDocument();
});
it('blocks duplicate clicks synchronously while preserving the exact report payload',async()=>{
  const s=session();const w=new CodingWorkspace(s,1);let resolve!:(v:CodingRecord)=>void;
  const send=vi.spyOn(s,'recordCodingOutcome').mockImplementation(()=>new Promise(r=>{resolve=r;}));
  w.edit(problem,{outcome:'attempted',seconds:'0'});const pending=w.submit(problem);await w.submit(problem);
  expect(send).toHaveBeenCalledOnce();w.edit(problem,{outcome:'solved'});expect(w.getSnapshot().drafts[21].outcome).toBe('attempted');
  resolve({...record,solving_time_seconds:0});await pending;
  expect(w.getSnapshot().revision).toBe(1);await w.submit(problem);expect(send).toHaveBeenCalledOnce();
});
it.each([new ApiError(0,'timeout'),new ApiError(500,'post-commit failure'),new ApiError(503,'outcome could not be confirmed'),new DOMException('cancelled','AbortError')])('pauses uncertain sends without retry: %s',async error=>{
  const s=session();const w=new CodingWorkspace(s,1);const send=vi.spyOn(s,'recordCodingOutcome').mockRejectedValue(error);
  await w.submit(problem);await w.submit(problem);expect(send).toHaveBeenCalledOnce();expect(w.getSnapshot().drafts[21].phase).toBe('uncertain');
});
it('rejects invalid time before sending and rejects unsafe/malformed API metadata',async()=>{
  const s=session();const w=new CodingWorkspace(s,1);const send=vi.spyOn(s,'recordCodingOutcome');w.edit(problem,{seconds:'-1'});await w.submit(problem);
  expect(send).not.toHaveBeenCalled();expect(w.getSnapshot().drafts[21].message).toContain('whole seconds');
  expect(()=>codingProblems([{...problem,official_url:'javascript:alert(1)'}])).toThrow();
  expect(()=>codingProblems([{...problem,official_url:'https://user:secret@example.com'}])).toThrow();
  expect(()=>codingStats({solved:0})).toThrow();
});
it('ignores late outcome responses after logout and a different student signs in',async()=>{
  const s=session();const w=new CodingWorkspace(s,1);let resolve!:(v:CodingRecord)=>void;vi.spyOn(s,'recordCodingOutcome').mockImplementation(()=>new Promise(r=>{resolve=r;}));
  const pending=w.submit(problem);s.logout();s.authenticate('different',3600);resolve(record);await pending;
  expect(w.getSnapshot().drafts).toEqual({});expect(w.getSnapshot().revision).toBe(0);
  expect(new CodingWorkspace(s,2).getSnapshot().drafts).toEqual({});
});
it.each(['codingCatalog','codingRecommendations'] as const)('distinguishes failed %s reads from empty catalog or filter matches',async method=>{
  const b=backend();const s=session();vi.spyOn(s,method).mockRejectedValue(new ApiError(503,'Read unavailable'));mount(s);
  expect(await screen.findByText(method==='codingCatalog'?/Coding catalog unavailable/:/Recommendations unavailable/)).toBeVisible();
  expect(screen.queryByText(/external coding catalog is empty/)).not.toBeInTheDocument();
  expect(screen.queryByText(/No coding problems match/)).not.toBeInTheDocument();
  expect(screen.getByRole('heading',{name:'Your coding history'})).toBeVisible();expect(reports(b.fetcher)).toHaveLength(0);
});
it('labels timezone-less history without interpreting it as browser-local time',async()=>{
  backend({history:[{...record,created_at:'2026-11-26T12:00:00'}]});mount();
  expect(await screen.findByText('2026-11-26 12:00:00 (backend time; timezone not supplied)')).toBeVisible();
});
it('does not accept a mismatched confirmation as proof of delivery',async()=>{
  const s=session();const w=new CodingWorkspace(s,1);vi.spyOn(s,'recordCodingOutcome').mockResolvedValue({...record,resource_id:99});
  await w.submit(problem);expect(w.getSnapshot().drafts[21].phase).toBe('uncertain');expect(w.getSnapshot().revision).toBe(0);
});
it('does not render late recommendation data after explicit logout',async()=>{
  backend();const s=session();let resolve!:(v:CodingProblem[])=>void;
  vi.spyOn(s,'codingRecommendations').mockImplementation(()=>new Promise(r=>{resolve=r;}));mount(s);
  await screen.findByRole('heading',{name:'Coding practice',level:1});
  await act(async()=>{s.logout();resolve([problem]);});
  expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeVisible();expect(screen.queryByRole('article')).not.toBeInTheDocument();
});


it('resets an incompatible difficulty when changing topic without changing platform',async()=>{
  const b=backend({hard:true});mount();await card();
  await userEvent.selectOptions(screen.getByLabelText('Difficulty'),'hard');
  await screen.findByRole('article',{name:'Synthetic Hard array problem'});
  await userEvent.selectOptions(screen.getByLabelText('Topic'),'4');
  expect(await screen.findByRole('article',{name:chef.title})).toBeVisible();
  expect(screen.getByLabelText('Platform')).toHaveValue('');
  expect(screen.getByLabelText('Difficulty')).toHaveValue('');
  expect(screen.getByText(/Difficulty reset to Automatic because.*this topic/)).toBeVisible();
  expect(screen.getByRole('option',{name:'Hard'})).toBeDisabled();
  expect(reports(b.fetcher)).toHaveLength(0);
});

it('disables a platform absent from the loaded catalog without writing',async()=>{
  const b=backend();const original=b.fetcher.getMockImplementation()!;
  b.fetcher.mockImplementation(async(input,init)=>{
    if(new URL(String(input),'http://test.local').pathname==='/api/dsa/problems')return json([problem]);
    return original(input,init);
  });
  mount();await card();
  expect(screen.getByRole('option',{name:'CodeChef'})).toBeDisabled();
  expect(screen.getByRole('option',{name:'LeetCode'})).not.toBeDisabled();
  expect(reports(b.fetcher)).toHaveLength(0);
});
