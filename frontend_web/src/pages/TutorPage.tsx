import {useCallback,useState,type FormEvent} from 'react';
import {useSession} from '../auth';
import {useTutor} from '../tutorWorkspace';
import {Card,PageTitle,Status} from '../components';
import {useResource} from '../useResource';
import {tutorModes,type TutorMode,type ChatMessage} from '../tutorContracts';

const modeLabels={concept:'Explain a concept',hint:'Give a hint',aptitude:'Aptitude help',programming:'Programming help'};
const prompts=[['Explain binary search','Explain binary search with a simple example.'],['Two-pointer hint','Give me a hint for solving a two-pointer problem.'],['Percentage practice','Help me solve a percentage aptitude question.']];
export function TutorPage(){
  const {session}=useSession();const {workspace,state}=useTutor();const [refresh,setRefresh]=useState(0);
  const active=state.active;const draft=state.drafts[active===null?'new':String(active)];
  const listRevision=refresh+state.revision;
  const loadSessions=useCallback(async(signal:AbortSignal)=>({revision:listRevision,rows:await session.conversations(signal)}),[session,listRevision]);
  const sessions=useResource(loadSessions);
  const choices=sessions.data?.revision===listRevision?sessions.data.rows:undefined;
  const available=active===null||Boolean(choices?.some(c=>c.id===active));
  const loadMessages=useCallback(async(signal:AbortSignal)=>({id:active,ready:active===null||available,rows:active===null||!available?[]:await session.tutorMessages(active,signal)}),[session,active,available]);
  const history=useResource(loadMessages,refresh+state.revision);
  const messages:ChatMessage[]=history.data?.id===active?history.data.rows:[];
  const historyReady=Boolean(choices)&&available&&!sessions.loading&&!history.loading&&!history.error&&history.data?.id===active&&history.data.ready;
  const locked=draft.phase!=='editing';
  const proof=draft.confirmation;
  const emptyThread=!messages.length&&!proof&&!history.loading&&!history.error;
  const outstanding=Object.entries(state.drafts).filter(([id,d])=>id!==(active===null?'new':String(active))&&d.phase!=='editing');
  function submit(e:FormEvent){e.preventDefault();if(historyReady)void workspace.send(active);}
  return <><PageTitle title="AI Tutor" description="Ask for an explanation or a hint. Guidance does not change official scores." />
    <div className="tutor-controls"><div className="field"><label htmlFor="tutor-conversation">Conversation history</label><select id="tutor-conversation" value={active??'new'} onChange={e=>workspace.select(e.target.value==='new'?null:Number(e.target.value))}>
      <option value="new">New conversation draft</option>{choices?.map(c=><option key={c.id} value={c.id}>{c.title||'Untitled conversation'} · #{c.id}</option>)}
      {active!==null&&!available&&<option value={active}>{!choices?'Selected conversation (loading history)':'Selected conversation unavailable'}</option>}
    </select></div><button className="button secondary" onClick={()=>workspace.select(null)}>New conversation</button>
      <button className="button secondary" disabled={sessions.loading||history.loading} onClick={()=>setRefresh(v=>v+1)}>Refresh history</button></div>
    {sessions.loading&&<Status>Loading conversations…</Status>}
    {sessions.error&&<Status error>Conversations unavailable. {sessions.error} Your draft is kept. Use Refresh history.</Status>}
    {active!==null&&!available&&choices&&<Status error>This conversation is unavailable. Choose another owned conversation or a new draft. No draft was transferred.</Status>}
    {history.error&&<Status error>Message history unavailable. {history.error} Your draft is kept. Refresh before sending.</Status>}
    {outstanding.length>0&&<details className="tutor-pending"><summary>Other pending or uncertain requests ({outstanding.length})</summary>{outstanding.map(([id,d])=><p key={id}>{id==='new'?'New conversation draft':`Conversation #${id}`}: {d.notice||'Request in progress. Navigation does not cancel backend work.'} <button className="text-button" onClick={()=>workspace.select(id==='new'?null:Number(id))}>Open retained draft</button></p>)}</details>}
    <div className="tutor-grid"><Card title={active===null?'Start tutoring':'Conversation'} className={`tutor-thread${emptyThread?' tutor-empty':''}`}>
      {history.loading&&active!==null&&<Status>Loading owned messages…</Status>}
      <div className="tutor-messages" role="region" aria-label="Conversation messages" tabIndex={0}>
        {!messages.length&&!proof&&<p className="muted">{active===null?'Your first send creates a conversation. Choose a prompt or write below.':'No messages saved in this conversation yet.'}</p>}
        {messages.map(m=><article key={m.id} className={`tutor-message ${m.role}`} aria-label={`${m.role==='user'?'You':'AI Tutor'} message`}><strong>{m.role==='user'?'You':'AI Tutor'}</strong><MessageText text={m.content}/></article>)}
        {proof&&!messages.some(m=>m.id===proof.reply.user_message_id)&&<article className="tutor-message user" aria-label="You message"><strong>You · confirmed send</strong><MessageText text={proof.text}/></article>}
        {proof&&!messages.some(m=>m.id===proof.reply.assistant_message_id)&&<article className="tutor-message assistant" aria-label="AI Tutor message"><strong>AI Tutor · saved reply</strong><MessageText text={proof.reply.answer}/></article>}
      </div>
    </Card><Card title="Your message" className="tutor-composer">
      {emptyThread&&<p className="tutor-empty-hint help-text">{active===null?'Your first send creates a conversation.':'No messages saved yet.'}</p>}
      {draft.notice&&<Status error={Boolean(draft.pending)||(!proof&&Boolean(draft.notice))}>{draft.notice}</Status>}
      {(draft.phase==='creating'||draft.phase==='sending')&&<Status>{draft.phase==='creating'?'Creating a conversation…':'Waiting for a tutor reply…'} Your message and mode are captured. No automatic retry.</Status>}
      {draft.phase==='uncertain'&&<p className="help-text">Refresh history is read-only and does not unlock this request. You may switch conversations safely. Reload/sign-out loses local recovery state, not server records; do not use it as a retry.</p>}
      <form onSubmit={submit} aria-label="Tutor message composer"><div className="field"><label htmlFor="tutor-mode">Tutor mode</label><select id="tutor-mode" value={draft.mode} disabled={locked} onChange={e=>workspace.edit(active,{mode:e.target.value as TutorMode})}>{tutorModes.map(mode=><option value={mode} key={mode}>{modeLabels[mode]}</option>)}</select></div>
        <div className="tutor-suggestions" aria-label="Suggested prompts">{prompts.map(([label,text])=><button type="button" className="button secondary" key={label} disabled={locked} onClick={()=>workspace.edit(active,{text})}>{label}</button>)}</div>
        <div className="field"><label htmlFor="tutor-message">Message</label><textarea id="tutor-message" rows={5} maxLength={8000} value={draft.text} disabled={locked} onChange={e=>workspace.edit(active,{text:e.target.value})} aria-describedby="tutor-message-help"/><small id="tutor-message-help">{draft.text.length}/8000 characters. Enter adds a new line. Only Send message sends.</small></div>
        <button className="button primary" disabled={locked||!historyReady||!draft.text.trim()} type="submit">Send message</button>
      </form>
    </Card></div>
    <details className="metric-definitions"><summary>Drafts, availability and privacy</summary><p>Drafts and mode are kept separately for each conversation during internal navigation. Reload, logout or expiry loses memory-only authentication, drafts and recovery state. History is stored by the backend. AI availability depends on server configuration; no credentials are entered here.</p></details>
  </>;
}
function MessageText({text}:{text:string}){
  // A small literal renderer, not HTML/Markdown execution. Fenced code is text only.
  return <div className="tutor-text">{text.split(/(```[\s\S]*?```)/g).map((part,i)=>part.startsWith('```')?
    <pre key={i} aria-label="Code"><code>{part.slice(3,-3).replace(/^[a-zA-Z0-9_+.-]*\r?\n/,'')}</code></pre>:<p key={i}>{part}</p>)}</div>;
}
