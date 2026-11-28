import { enumLabel } from '../displayText';
import { useCallback, useState, type FormEvent } from 'react';
import { useSession } from '../auth';
import { useCoding } from '../codingWorkspace';
import { Card, PageTitle, Status } from '../components';
import { useResource } from '../useResource';
import { outcomes, discoveryPlatforms, type CodingProblem, type Outcome } from '../codingContracts';

const labels:Record<string,string>={leetcode:'LeetCode',codechef:'CodeChef',codeforces:'Codeforces',attempted:'Attempted',solved:'Solved',need_help:'Need help',skipped:'Skipped'};
function timestamp(value:string){
  // Some SQLite responses omit an offset. Do not invent a browser-local timezone.
  return /(?:Z|[+-]\d{2}:\d{2})$/i.test(value)?new Date(value).toLocaleString():`${value.replace('T',' ')} (backend time; timezone not supplied)`;
}
export function CodingPractice(){
  const {session}=useSession();const {state}=useCoding();const [refresh,setRefresh]=useState(0);
  const [filterNotice,setFilterNotice]=useState('');
  const [platform,setPlatform]=useState('');const [difficulty,setDifficulty]=useState('');const [topic,setTopic]=useState('');
  const catalogLoad=useCallback((signal:AbortSignal)=>session.codingCatalog(signal),[session]);
  const catalog=useResource(catalogLoad,refresh);
  const recommendationsLoad=useCallback((signal:AbortSignal)=>session.codingRecommendations({
    ...(platform?{platform}:{}),...(difficulty?{difficulty}:{}),...(topic?{topic_id:Number(topic)}:{}),
  },signal),[session,platform,difficulty,topic]);
  const recommendations=useResource(recommendationsLoad,refresh+state.revision);
  const topics=[...new Map((catalog.data||[]).map(p=>[p.topic_id,{id:p.topic_id,name:`${p.subject_name} / ${p.topic_name}`}])).values()].sort((a,b)=>a.name.localeCompare(b.name));
  const available=(p:string,t:string)=>(catalog.data||[]).filter(row=>(!p||row.platform===p)&&(!t||row.topic_id===Number(t)));
  function changePlatform(next:string){
    let nextTopic=topic;
    const notices:string[]=[];
    if(catalog.data&&topic&&!available(next,topic).length){nextTopic='';setTopic('');notices.push('Topic reset to All topics because it has no loaded problems on this platform.');}
    if(catalog.data&&difficulty&&!available(next,nextTopic).some(row=>row.difficulty===difficulty)){setDifficulty('');notices.push('Difficulty reset to Automatic because the selected difficulty has no loaded problems for these filters.');}
    setPlatform(next);setFilterNotice(notices.join(' '));
  }
  function changeTopic(next:string){
    if(catalog.data&&difficulty&&!available(platform,next).some(row=>row.difficulty===difficulty)){setDifficulty('');setFilterNotice('Difficulty reset to Automatic because the selected difficulty has no loaded problems for this topic.');}
    else setFilterNotice('');
    setTopic(next);
  }
  const paused=Object.values(state.drafts).filter(d=>d.phase==='uncertain'||d.phase==='sending');
  return <><div className="heading-row"><PageTitle title="Coding practice" description="Choose an official problem. Record your experience separately." />
    <button className="button secondary" onClick={()=>setRefresh(v=>v+1)} disabled={catalog.loading||recommendations.loading}>Refresh problems</button></div>
    <p className="help-text">Outcomes and optional time are self-reported and unverified. Opening a link records nothing. Coding reports are separate from MCQ path completion.</p>
    <CodingHistory catalog={catalog.data} />
    {paused.length>0&&<Card title="Reports awaiting confirmation"><p>History refresh cannot prove which request created a similar record. No automatic retry is made.</p>
      {paused.map(d=><div key={d.problem.id} className="coding-pending"><strong>{d.problem.title}</strong><p>{d.phase==='sending'?'Saving report…':d.message}</p>
        <p className="help-text">Retained report: {labels[d.outcome]} · {d.seconds.trim()===''?'time unavailable':`${d.seconds} reported seconds`}</p></div>)}</Card>}
    <Card title="Recommended problems"><div className="assessment-filters">
      <div className="field"><label htmlFor="coding-platform">Platform</label><select id="coding-platform" value={platform} onChange={e=>changePlatform(e.target.value)}><option value="">All platforms</option>{discoveryPlatforms.map(p=><option key={p} value={p} disabled={Boolean(catalog.data)&&!available(p,'').length}>{labels[p]}</option>)}</select></div>
      <div className="field"><label htmlFor="coding-topic">Topic</label><select id="coding-topic" value={topic} onChange={e=>changeTopic(e.target.value)}><option value="">All topics</option>{topics.map(t=><option key={t.id} value={t.id} disabled={Boolean(catalog.data)&&!available(platform,String(t.id)).length}>{t.name}</option>)}</select></div>
      <div className="field"><label htmlFor="coding-difficulty">Difficulty</label><select id="coding-difficulty" value={difficulty} onChange={e=>{setDifficulty(e.target.value);setFilterNotice('');}}><option value="">Automatic</option>{['easy','medium','hard'].map(d=><option key={d} value={d} disabled={Boolean(catalog.data)&&!available(platform,topic).some(row=>row.difficulty===d)}>{enumLabel(d)}</option>)}</select></div>
    </div><p className="help-text">Disabled choices have no loaded problems in the current catalog. Platform and topic changes may reset incompatible filters; any reset is reported below.</p>
      {filterNotice&&<Status>{filterNotice}</Status>}
      <p className="help-text">{difficulty?`Explicit ${difficulty} overrides automatic difficulty; no difficulty fallback is applied.`:'Automatic difficulty and ranking come from your backend topic evidence.'}</p>
      {catalog.loading&&<Status>Loading coding catalog…</Status>}
      {catalog.error&&<Status error>Coding catalog unavailable: {catalog.error} Use Refresh problems. This is not an empty catalog.</Status>}
      {catalog.data?.length===0&&<Status>The external coding catalog is empty. An administrator must load curated problems. History remains available above.</Status>}
      {recommendations.loading&&<Status>Loading recommendations…</Status>}
      {recommendations.error&&<Status error>Recommendations unavailable: {recommendations.error} Use Refresh problems.</Status>}
      {Boolean(catalog.data?.length)&&recommendations.data&&<>
        <p className="help-text">{recommendations.data.length} recommendations. Backend ordering is preserved; previously self-reported solved problems may appear for review.</p>
        {!recommendations.data.length&&<Status>No coding problems match these filters. Change the topic, platform or difficulty; no different selection was substituted. History is still available above.</Status>}
        <div className="coding-problems">{recommendations.data.map(p=><ProblemCard key={p.id} problem={p}/>)}</div>
      </>}
    </Card>
  </>;
}
function ProblemCard({problem:p}:{problem:CodingProblem}){
  const {workspace,state}=useCoding();const draft=state.drafts[p.id];const phase=draft?.phase||'editing';
  function submit(e:FormEvent){e.preventDefault();void workspace.submit(p);}
  return <article className="coding-problem" aria-label={p.title}><div className="heading-row"><h3>{p.title}</h3><span>{labels[p.platform]} · {enumLabel(p.difficulty)}</span></div>
    <p className="help-text">{p.subject_name} / {p.topic_name}</p>
    {p.self_reported_solved&&<strong className="coding-badge">Previously self-reported solved · review (unverified)</strong>}
    {p.coverage_fallback&&<Status>Coverage fallback · preferred {p.preferred_difficulty||'difficulty unavailable'}. See the backend reason below.</Status>}
    <p className="coding-reason">{p.recommendation_reason||'Recommendation reason unavailable.'}</p>
    {p.verification_status==='title_only_js_required'&&<p className="help-text">Read the full problem statement on CodeChef.</p>}
    <a className="button primary" href={p.official_url} target="_blank" rel="noopener noreferrer">Open problem<span className="visually-hidden">: {p.title} (new tab)</span> ↗</a>
    <details><summary>Problem details</summary>
      <p className="literal-content">{p.description||'No description is available.'}</p>
      <p>{p.difficulty_source==='editorial'?'Difficulty is an editorial normalized estimate, not a platform rating or cross-platform equivalence.':p.difficulty_source==='platform_label'?`Platform difficulty: ${p.platform_difficulty||'unavailable'}. The normalized label retains that platform label.`:'Legacy normalized difficulty; original provenance is unavailable.'}</p>
      <p className="help-text">Verification: {p.verification_status==='title_only_js_required'?'Page title checked; full statement not reviewed':p.verification_status==='content_verified'||p.verification_status==='statement_reviewed'?'Problem statement reviewed':'Listing check details unavailable'}{p.verified_on?` · ${p.verified_on}`:''}. Availability can change; this is not external submission verification.</p>
    </details>
    <form onSubmit={submit} aria-label={`Report outcome for ${p.title}`}><fieldset disabled={phase!=='editing'}><legend>Self-reported outcome (unverified)</legend><div className="coding-report-fields">
      <div className="field"><label htmlFor={`outcome-${p.id}`}>Outcome for {p.title}</label><select id={`outcome-${p.id}`} value={draft?.outcome||'attempted'} onChange={e=>workspace.edit(p,{outcome:e.target.value as Outcome})}>{outcomes.map(o=><option value={o} key={o}>{labels[o]}</option>)}</select></div>
      <div className="field"><label htmlFor={`seconds-${p.id}`}>Optional self-reported seconds for {p.title}</label><input id={`seconds-${p.id}`} type="number" min={0} step={1} value={draft?.seconds||''} onChange={e=>workspace.edit(p,{seconds:e.target.value})}/><small>Leave blank if unavailable; zero is a reported value.</small></div>
    </div><button className="button secondary" type="submit">{phase==='sending'?'Saving…':'Save outcome'}</button></fieldset></form>
    {phase==='sending'&&<Status>Saving your self-reported outcome… Do not resend.</Status>}
    {draft?.message&&<Status error={phase!=='saved'}>{draft.message}</Status>}
    {phase==='saved'&&<button className="text-button" onClick={()=>workspace.newReport(p.id)}>Record a separate new outcome</button>}
    {phase==='uncertain'&&<p className="help-text">This form stays paused even after history refresh. Reload/sign-out clears local drafts, not saved records; do not use it as a write retry.</p>}
  </article>;
}
function CodingHistory({catalog}:{catalog:CodingProblem[]|undefined}){
  const {session}=useSession();const {state}=useCoding();const [refresh,setRefresh]=useState(0);
  const historyLoad=useCallback((signal:AbortSignal)=>session.codingHistory(signal),[session]);
  const statsLoad=useCallback((signal:AbortSignal)=>session.codingStats(signal),[session]);
  const history=useResource(historyLoad,refresh+state.revision);const stats=useResource(statsLoad,refresh+state.revision);
  const namesLoad=useCallback(async(signal:AbortSignal)=>{
    const known=new Map((catalog||[]).map(p=>[p.id,p]));
    await Promise.all([...new Set(history.data?.map(r=>r.resource_id)||[])].filter(id=>!known.has(id)).map(async id=>{
      try{const p=await session.codingProblem(id,signal);if(p.id===id)known.set(id,p);}catch{/* Preserve the record even when its catalog metadata is unavailable. */}
    }));return known;
  },[session,catalog,history.data]);
  const names=useResource(namesLoad);
  return <Card title="Your coding history"><div className="heading-row"><p className="help-text">Counts are outcome records, not distinct problems or verified external submissions.</p><button className="button secondary" disabled={history.loading||stats.loading} onClick={()=>setRefresh(v=>v+1)}>Refresh history and statistics</button></div>
    {stats.loading&&<Status>Loading coding statistics…</Status>}{stats.error&&<Status error>Statistics unavailable: {stats.error}</Status>}
    {stats.data&&<><dl className="coding-stats">{outcomes.map(o=><div key={o}><dt>{labels[o]} records</dt><dd>{stats.data![o]}</dd></div>)}</dl>
      <p className="help-text">{stats.data.self_reported_count} unverified records · {stats.data.verified_count} verified records · Average reported time: {stats.data.average_solving_time_seconds===null?'Unavailable':`${stats.data.average_solving_time_seconds}s`}. Optional student reports, not measured solving time.</p></>}
    {history.loading&&<Status>Loading coding history…</Status>}{history.error&&<Status error>History unavailable: {history.error}</Status>}
    {history.data&&(history.data.length?<ul className="coding-history">{history.data.map(r=>{const p=names.data?.get(r.resource_id);return <li key={r.id}><strong>{p?p.title:names.loading?'Loading problem name…':'Problem metadata unavailable'}</strong>
      <p>{p?labels[p.platform]:'Platform unavailable'} · {labels[r.outcome]} · <time dateTime={r.created_at}>{timestamp(r.created_at)}</time></p>
      <p className="help-text">{r.solving_time_seconds===null?'Reported time unavailable':`${r.solving_time_seconds}s self-reported time`} · {r.completion_source==='self_reported'?'Self-reported':'Recorded source: verified'} · {r.verified?'Verified flag from backend':'Unverified'}</p></li>;})}</ul>:<p>No external coding outcome records yet.</p>)}
  </Card>;
}
