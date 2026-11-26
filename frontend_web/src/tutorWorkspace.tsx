import {createContext,useContext,useEffect,useState,useSyncExternalStore,type ReactNode} from 'react';
import {ApiError,StudentSession,TutorFailure} from './api';
import {tutorModes,type TutorMode,type TutorPayload,type TutorReply} from './tutorContracts';

export interface TutorDraft {
  text:string;mode:TutorMode;phase:'editing'|'creating'|'sending'|'uncertain';notice:string;
  pending:TutorPayload|null;confirmation:{reply:TutorReply;text:string}|null;
}
interface State {active:number|null;drafts:Record<string,TutorDraft>;revision:number}
const fresh=():TutorDraft=>({text:'',mode:'concept',phase:'editing',notice:'',pending:null,confirmation:null});
const initial=():State=>({active:null,drafts:{new:fresh()},revision:0});
const key=(id:number|null)=>id===null?'new':String(id);
export class TutorWorkspace {
  private state=initial();private empty=initial();private listeners=new Set<()=>void>();private generation:number;
  constructor(private session:StudentSession,readonly studentId:number){this.generation=session.getSnapshot().generation;}
  private current=()=>this.session.getSnapshot().authenticated&&this.session.getSnapshot().generation===this.generation;
  subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn);};};
  getSnapshot=()=>this.current()?this.state:this.empty;
  clear(){this.state=initial();this.listeners.forEach(fn=>fn());}
  private set(patch:Partial<State>){if(this.current()){this.state={...this.state,...patch};this.listeners.forEach(fn=>fn());}}
  private patch(id:number|null,patch:Partial<TutorDraft>){this.set({drafts:{...this.state.drafts,[key(id)]:{...(this.state.drafts[key(id)]||fresh()),...patch}}});}
  select(id:number|null){
    if(!this.current()||(id!==null&&(!Number.isSafeInteger(id)||id<1)))return;
    if(!this.state.drafts[key(id)])this.patch(id,fresh());this.set({active:id});
  }
  edit(id:number|null,patch:{text?:string;mode?:TutorMode}){
    if(!this.current())return;const draft=this.state.drafts[key(id)];
    if(draft?.phase!=='editing')return;this.patch(id,{...patch,notice:''});
  }
  async send(id:number|null){
    if(!this.current())return;const draft=this.state.drafts[key(id)];
    if(!draft||draft.phase!=='editing')return;
    if(!draft.text.trim()||draft.text.length>8000||!tutorModes.includes(draft.mode)){this.patch(id,{notice:'Enter a message of 1–8000 characters and choose a tutor mode.'});return;}
    const payload=Object.freeze({message:draft.text,mode:draft.mode});
    let target=id;
    this.patch(target,{phase:target===null?'creating':'sending',pending:payload,notice:'',confirmation:null});
    try{
      if(target===null){
        const created=await this.session.createConversation();if(!this.current())return;
        // Transfer only after a confirmed creation. An uncertain creation never retries.
        if(this.state.drafts[key(created.id)])throw new ApiError(502,'Conversation identity conflicted with an existing draft.');
        target=created.id;
        this.set({drafts:{...this.state.drafts,new:{...fresh(),mode:payload.mode},[key(target)]:{...draft,phase:'sending',pending:payload,confirmation:null,notice:''}},
          ...(this.state.active===null?{active:target}:{}),revision:this.state.revision+1});
      }
      const reply=await this.session.sendTutorMessage(target,payload);if(!this.current())return;
      if(reply.session_id!==target)throw new ApiError(502,'Mismatched conversation');
      this.patch(target,{text:'',phase:'editing',pending:null,confirmation:{reply,text:payload.message},notice:'Reply saved. Guidance does not change official scores.'});
      this.set({revision:this.state.revision+1});
    }catch(error){
      if(!this.current())return;
      if(error instanceof TutorFailure||(error instanceof ApiError&&[403,404,422].includes(error.status))){
        this.patch(target,{phase:'editing',pending:null,notice:`${error instanceof TutorFailure?error.message:'The request was rejected. Refresh history and check your message or conversation.'} Your draft is kept; no message was saved.`});
      }else{
        this.patch(target,{phase:'uncertain',notice:target===null?
          'Conversation creation is uncertain. A conversation may already exist. This new draft is paused; refresh history and inspect conversations. Names and timestamps cannot prove which creation succeeded. No retry was made.':
          'Message delivery is uncertain. Your original draft and mode are kept. Sending is paused for this conversation. Refresh history to inspect saved messages; matching text, even with newer IDs, cannot prove this send succeeded. No retry was made.'});
      }
    }
  }
}
const Context=createContext<TutorWorkspace|null>(null);
export function TutorProvider({session,studentId,children}:{session:StudentSession;studentId:number;children:ReactNode}){
  const [workspace]=useState(()=>new TutorWorkspace(session,studentId));
  useEffect(()=>{const generation=session.getSnapshot().generation;return session.subscribe(()=>{if(session.getSnapshot().generation!==generation)workspace.clear();});},[session,workspace]);
  return <Context.Provider value={workspace}>{children}</Context.Provider>;
}
export function useTutor(){const workspace=useContext(Context);if(!workspace)throw new Error('Missing tutor scope');return {workspace,state:useSyncExternalStore(workspace.subscribe,workspace.getSnapshot)};}
