import {StrictMode} from 'react';
import {act,render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {MemoryRouter} from 'react-router-dom';
import {afterEach,expect,it,vi} from 'vitest';
import {App} from '../App';
import {ApiError,StudentSession,TutorFailure,safeDestination} from '../api';
import {TutorWorkspace} from '../tutorWorkspace';
import {chatMessages,tutorReply,type Conversation,type ChatMessage} from '../tutorContracts';
import {student,json,emptyMetrics} from './fixtures';

const date='2026-11-26T14:00:00Z';
const conversation:Conversation={id:1,title:'First conversation',created_at:date,updated_at:date};
const second={...conversation,id:2,title:'Second conversation'};
const reply={session_id:1,user_message_id:3,assistant_message_id:4,answer:'Mocked explanation\n```python\nprint("<script>literal</script>")\n```',suggested_actions:[],created_at:date};
const old:ChatMessage[]=[{id:1,session_id:1,role:'user',content:'Same message',created_at:date},{id:2,session_id:1,role:'assistant',content:'Older identical exchange',created_at:date}];
const sessions:StudentSession[]=[];
afterEach(()=>{sessions.forEach(s=>s.logout());sessions.length=0;});
function session(){const s=new StudentSession();s.authenticate('synthetic',3600);sessions.push(s);return s;}
function mount(s=session()){render(<StrictMode><MemoryRouter initialEntries={['/ai-tutor']}><App session={s}/></MemoryRouter></StrictMode>);return s;}
function backend(options:{existing?:boolean;success?:boolean;lostSend?:boolean;lostCreate?:boolean;malformed?:boolean;failure?:[number,string];history?:ChatMessage[]}={}){
  const conversations=options.existing?[conversation,second]:[];const messages:Record<number,ChatMessage[]>={1:[...(options.history||[])],2:[{id:8,session_id:2,role:'assistant',content:'Second owned history',created_at:date}]};
  const f=vi.spyOn(globalThis,'fetch').mockImplementation(async(input,init)=>{
    const p=new URL(String(input),'http://test.local').pathname;
    if(p==='/api/students/me')return json(student);
    if(p==='/api/chat/sessions'&&init?.method==='POST'){
      conversations.push(conversation);if(options.lostCreate)throw new TypeError('lost');return json(conversation,201);
    }
    if(p==='/api/chat/sessions')return json(conversations);
    if(/^\/api\/chat\/sessions\/\d+\/messages$/.test(p)){
      const id=Number(p.split('/')[4]);
      if(init?.method!=='POST')return json(messages[id]||[]);
      if(options.failure)return json({detail:options.failure[1]},options.failure[0]);
      if(!options.success&&!options.lostSend&&!options.malformed)return json({detail:'AI tutoring is not configured'},503);
      const payload=JSON.parse(init.body as string);
      const result={...reply,session_id:id};
      messages[id]=[...(messages[id]||[]),{id:3,session_id:id,role:'user',content:payload.message,created_at:date},{id:4,session_id:id,role:'assistant',content:result.answer,created_at:date}];
      if(options.lostSend)throw new TypeError('lost');return options.malformed?json({session_id:id}):json(result);
    }
    if(p==='/api/adaptive/mastery')return json(emptyMetrics);
    if(p==='/api/adaptive/recommendations'||p==='/api/assessments/history')return json([]);
    throw new Error('Unexpected '+p);
  });return {f,messages,conversations};
}
const posts=(f:ReturnType<typeof backend>['f'])=>f.mock.calls.filter(([,i])=>i?.method==='POST');
async function ready(){await waitFor(()=>expect(screen.getByRole('button',{name:'Refresh history'})).toBeEnabled());}
async function fill(text='Same message'){await ready();await userEvent.type(screen.getByLabelText('Message',{exact:true}),text);}

it('shows first-use composer, mode and conversation controls without render/StrictMode writes',async()=>{
  const b=backend();mount();await ready();
  expect(screen.getByLabelText('Message',{exact:true})).toBeVisible();expect(screen.getByLabelText('Tutor mode')).toBeVisible();
  expect(screen.getByRole('button',{name:'New conversation'})).toBeVisible();expect(screen.getByLabelText('Conversation history')).toBeVisible();
  expect(posts(b.f)).toHaveLength(0);
});
it('suggestions populate the draft without sending and Enter alone inserts a newline',async()=>{
  const b=backend();mount();await ready();await userEvent.click(screen.getByRole('button',{name:'Explain binary search'}));
  const draft=screen.getByLabelText('Message',{exact:true});expect(draft).toHaveValue('Explain binary search with a simple example.');
  await userEvent.click(draft);await userEvent.keyboard('{End}{Enter}extra');
  expect(draft).toHaveValue('Explain binary search with a simple example.\nextra');expect(posts(b.f)).toHaveLength(0);
});
it('creates and sends only explicitly, captures selected mode, and displays genuine mocked response safely',async()=>{
  const b=backend({success:true});mount();await fill('Explain this\n<script>literal</script>');
  await userEvent.selectOptions(screen.getByLabelText('Tutor mode'),'programming');await userEvent.click(screen.getByRole('button',{name:'Send message'}));
  expect(await screen.findByText(/Reply saved/)).toBeVisible();
  expect(await screen.findByText('print("<script>literal</script>")')).toBeVisible();expect(document.querySelector('.tutor-messages script')).toBeNull();
  expect(screen.getByLabelText('Message',{exact:true})).toHaveValue('');expect(screen.getByLabelText('Tutor mode')).toHaveValue('programming');
  expect(posts(b.f)).toHaveLength(2);expect(JSON.parse(posts(b.f)[1][1]!.body as string)).toEqual({message:'Explain this\n<script>literal</script>',mode:'programming'});
});
it('preserves separate drafts and modes across conversations and internal navigation',async()=>{
  backend({existing:true});mount();await fill('New draft');await userEvent.selectOptions(screen.getByLabelText('Tutor mode'),'hint');
  await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'1');await fill('First draft');await userEvent.selectOptions(screen.getByLabelText('Tutor mode'),'aptitude');
  await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'2');await fill('Second draft');
  await userEvent.click(screen.getByRole('link',{name:'Dashboard'}));await screen.findByRole('heading',{name:'Your preparation, at a glance'});
  await userEvent.click(screen.getByRole('link',{name:'AI Tutor'}));expect(screen.getByLabelText('Message',{exact:true})).toHaveValue('Second draft');
  await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'1');expect(screen.getByLabelText('Message',{exact:true})).toHaveValue('First draft');expect(screen.getByLabelText('Tutor mode')).toHaveValue('aptitude');
  await userEvent.click(screen.getByRole('button',{name:'New conversation'}));expect(screen.getByLabelText('Message',{exact:true})).toHaveValue('New draft');expect(screen.getByLabelText('Tutor mode')).toHaveValue('hint');
});
it.each([[503,'AI tutoring is not configured'],[503,'The AI tutoring provider is unavailable'],[502,'The AI provider returned an invalid response'],[429,'AI request rate limit exceeded']] as [number,string][])('retains the draft after confirmed rollback %i %s',async(status,detail)=>{
  const b=backend({failure:[status,detail]});mount();await fill();await userEvent.click(screen.getByRole('button',{name:'Send message'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('Your draft is kept; no message was saved.');
  expect(screen.getByLabelText('Message',{exact:true})).toHaveValue('Same message');await ready();
  expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled();expect(posts(b.f)).toHaveLength(2);
});
it.each(['lostSend','malformed'] as const)('pauses uncertain %s without retry or text-based confirmation',async kind=>{
  const b=backend({existing:true,history:old,[kind]:true});mount();await ready();await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'1');await fill();
  await userEvent.click(screen.getByRole('button',{name:'Send message'}));await screen.findByText(/Message delivery is uncertain/);
  await userEvent.click(screen.getByRole('button',{name:'Refresh history'}));await ready();
  expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();expect(screen.getByLabelText('Message',{exact:true})).toHaveValue('Same message');expect(posts(b.f)).toHaveLength(1);
  expect(screen.getByText('Older identical exchange')).toBeVisible();
  await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'2');expect(await screen.findByText('Second owned history')).toBeVisible();
  expect(screen.getByLabelText('Message',{exact:true})).toHaveValue('');
  await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'1');expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();
});
it('keeps older identical messages from confirming an unknown send even without a fresh pair',async()=>{
  backend({existing:true,history:old,failure:[500,'Unknown failure']});mount();await ready();await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'1');await fill();
  await userEvent.click(screen.getByRole('button',{name:'Send message'}));await screen.findByText(/Message delivery is uncertain/);await userEvent.click(screen.getByRole('button',{name:'Refresh history'}));await ready();
  expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();expect(screen.queryByText(/Reply saved/)).not.toBeInTheDocument();
});
it('pauses uncertain creation even after a newly listed conversation appears',async()=>{
  const b=backend({lostCreate:true});mount();await fill();await userEvent.click(screen.getByRole('button',{name:'Send message'}));
  await screen.findByText(/Conversation creation is uncertain/);await userEvent.click(screen.getByRole('button',{name:'Refresh history'}));await ready();
  expect(screen.getByRole('option',{name:/First conversation/})).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button',{name:'New conversation'}));expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();expect(posts(b.f)).toHaveLength(1);
});
it('ignores stale history after switching conversations',async()=>{
  backend({existing:true});const s=session();let resolve!:(v:ChatMessage[])=>void;
  vi.spyOn(s,'tutorMessages').mockImplementation((id)=>id===1?new Promise(r=>{resolve=r;}):Promise.resolve([{id:8,session_id:2,role:'assistant',content:'Second owned history',created_at:date}]));
  mount(s);await ready();await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'1');await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'2');await screen.findByText('Second owned history');
  await act(async()=>{resolve(old);});expect(screen.queryByText('Older identical exchange')).not.toBeInTheDocument();
});
it('does not leak raw provider errors or classify unknown 503 details as rollback',async()=>{
  backend({failure:[503,'private provider credentials here']});mount();await fill();await userEvent.click(screen.getByRole('button',{name:'Send message'}));
  expect(await screen.findByText(/Message delivery is uncertain/)).toBeVisible();expect(screen.queryByText(/private provider/)).not.toBeInTheDocument();
});
it('keeps composer usable while history read failures prevent writes',async()=>{
  backend();const s=session();vi.spyOn(s,'conversations').mockRejectedValue(new ApiError(503,'Unavailable'));mount(s);
  expect(await screen.findByRole('alert')).toHaveTextContent('Conversations unavailable');await userEvent.type(screen.getByLabelText('Message',{exact:true}),'Kept');
  expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();expect(screen.getByLabelText('Message',{exact:true})).toHaveValue('Kept');
});
it('validates conversation ownership projections and malformed success contracts',()=>{
  expect(()=>chatMessages(old,2)).toThrow();expect(()=>chatMessages([old[0],old[0]],1)).toThrow();expect(()=>tutorReply({...reply,answer:''})).toThrow();
  expect(safeDestination('/ai-tutor')).toBe('/ai-tutor');expect(safeDestination('/ai-tutor?redirect=https://bad.test')).toBe('/dashboard');
});
it('guards double clicks and captures conversation/message/mode while switching safely',async()=>{
  const s=session();const w=new TutorWorkspace(s,1);let resolve!:(v:typeof reply)=>void;w.select(1);w.edit(1,{text:'Captured',mode:'hint'});
  const send=vi.spyOn(s,'sendTutorMessage').mockImplementation(()=>new Promise(r=>{resolve=r;}));const pending=w.send(1);await w.send(1);
  w.select(2);w.edit(2,{text:'Another draft',mode:'aptitude'});w.edit(1,{text:'Changed',mode:'concept'});
  resolve(reply);await pending;expect(send).toHaveBeenCalledOnce();expect(send.mock.calls[0]).toEqual([1,{message:'Captured',mode:'hint'}]);expect(w.getSnapshot().active).toBe(2);expect(w.getSnapshot().drafts['2'].text).toBe('Another draft');
});
it('does not duplicate creation or send while first creation is pending',async()=>{
  const s=session();const w=new TutorWorkspace(s,1);let resolve!:(v:Conversation)=>void;w.edit(null,{text:'New message'});
  const create=vi.spyOn(s,'createConversation').mockImplementation(()=>new Promise(r=>{resolve=r;}));const send=vi.spyOn(s,'sendTutorMessage').mockResolvedValue(reply);
  const pending=w.send(null);await w.send(null);w.select(2);resolve(conversation);await pending;
  expect(create).toHaveBeenCalledOnce();expect(send).toHaveBeenCalledOnce();expect(w.getSnapshot().active).toBe(2);
});
it.each([new ApiError(0,'timeout'),new DOMException('cancelled','AbortError')])('treats interrupted sends as uncertain: %s',async error=>{
  const s=session();const w=new TutorWorkspace(s,1);w.select(1);w.edit(1,{text:'Kept'});const send=vi.spyOn(s,'sendTutorMessage').mockRejectedValue(error);
  await w.send(1);await w.send(1);expect(w.getSnapshot().drafts['1'].phase).toBe('uncertain');expect(send).toHaveBeenCalledOnce();
});
it('ignores late writes after logout and a different student signs in',async()=>{
  const s=session();const w=new TutorWorkspace(s,1);w.select(1);w.edit(1,{text:'Private draft'});let resolve!:(v:typeof reply)=>void;vi.spyOn(s,'sendTutorMessage').mockImplementation(()=>new Promise(r=>{resolve=r;}));
  const pending=w.send(1);s.logout();s.authenticate('other',3600);resolve(reply);await pending;expect(w.getSnapshot().drafts.new.text).toBe('');expect(w.getSnapshot().drafts['1']).toBeUndefined();
  expect(new TutorWorkspace(s,2).getSnapshot().drafts.new.mode).toBe('concept');
});
it.each(['logout','expire'] as const)('clears tutor UI after %s',async method=>{
  backend();const s=mount();await fill('Private draft');await act(async()=>{s[method]();});
  expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeVisible();expect(screen.queryByLabelText('Message',{exact:true})).not.toBeInTheDocument();
});
it('protects direct tutor routing without authenticated reads',async()=>{
  const f=vi.spyOn(globalThis,'fetch');const s=new StudentSession();sessions.push(s);mount(s);expect(await screen.findByRole('heading',{name:'Welcome back'})).toBeVisible();expect(f).not.toHaveBeenCalled();
});
it('reuses a confirmed conversation only after an explicit retry of a rolled-back message',async()=>{
  const s=session();const w=new TutorWorkspace(s,1);w.edit(null,{text:'Kept original',mode:'hint'});
  const create=vi.spyOn(s,'createConversation').mockResolvedValue(conversation);
  const send=vi.spyOn(s,'sendTutorMessage').mockRejectedValueOnce(new TutorFailure(503,'Not configured')).mockResolvedValueOnce(reply);
  await w.send(null);expect(send).toHaveBeenCalledOnce();expect(w.getSnapshot().drafts['1'].text).toBe('Kept original');
  await w.send(1);expect(create).toHaveBeenCalledOnce();expect(send).toHaveBeenCalledTimes(2);expect(send.mock.calls[1]).toEqual([1,{message:'Kept original',mode:'hint'}]);
});
it('keeps malformed creation uncertain and preserves existing conversation drafts on an identity conflict',async()=>{
  const s=session();const w=new TutorWorkspace(s,1);w.select(1);w.edit(1,{text:'Existing draft'});w.select(null);w.edit(null,{text:'New draft'});
  vi.spyOn(s,'createConversation').mockResolvedValue(conversation);const send=vi.spyOn(s,'sendTutorMessage');
  await w.send(null);expect(w.getSnapshot().drafts.new.phase).toBe('uncertain');expect(w.getSnapshot().drafts['1'].text).toBe('Existing draft');expect(send).not.toHaveBeenCalled();
});
it('treats malformed conversation-creation responses as uncertain rather than retrying',async()=>{
  backend();const s=session();vi.spyOn(s,'createConversation').mockRejectedValue(new ApiError(502,'Malformed response'));mount(s);await fill();
  await userEvent.click(screen.getByRole('button',{name:'Send message'}));expect(await screen.findByText(/Conversation creation is uncertain/)).toBeVisible();expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();
});
it('blocks sends when owned message history is missing or foreign',async()=>{
  backend({existing:true});const s=session();vi.spyOn(s,'tutorMessages').mockRejectedValue(new ApiError(404,'Unavailable or not owned'));mount(s);await ready();
  await userEvent.selectOptions(screen.getByLabelText('Conversation history'),'1');await screen.findByText(/Message history unavailable/);await userEvent.type(screen.getByLabelText('Message',{exact:true}),'Kept');
  expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();expect(screen.queryByText('Second owned history')).not.toBeInTheDocument();
});
