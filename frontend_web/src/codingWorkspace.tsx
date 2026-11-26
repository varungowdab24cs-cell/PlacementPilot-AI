import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from 'react';
import { ApiError, StudentSession } from './api';
import { outcomes, type CodingProblem, type Outcome, type OutcomePayload } from './codingContracts';

interface Draft { problem:CodingProblem; outcome:Outcome; seconds:string; phase:'editing'|'sending'|'uncertain'|'saved'; message:string; pending:OutcomePayload|null }
interface State { drafts:Record<number,Draft>; revision:number }
const initial=():State=>({drafts:{},revision:0});
export class CodingWorkspace {
  private state=initial(); private empty=initial(); private listeners=new Set<()=>void>(); private generation:number;
  constructor(private session:StudentSession,readonly studentId:number) {this.generation=session.getSnapshot().generation;}
  private current=()=>this.session.getSnapshot().authenticated&&this.session.getSnapshot().generation===this.generation;
  subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn);};};
  getSnapshot=()=>this.current()?this.state:this.empty;
  clear(){this.state=initial();this.listeners.forEach(fn=>fn());}
  private set(state:State){if(this.current()){this.state=state;this.listeners.forEach(fn=>fn());}}
  private patch(id:number,patch:Partial<Draft>){this.set({...this.state,drafts:{...this.state.drafts,[id]:{...this.state.drafts[id],...patch}}});}
  edit(problem:CodingProblem,patch:{outcome?:Outcome;seconds?:string}){
    if(!this.current())return;
    const draft=this.state.drafts[problem.id];
    if(draft&&draft.phase!=='editing')return;
    this.patch(problem.id,{...(draft||{problem,outcome:'attempted',seconds:'',phase:'editing',message:'',pending:null}),...patch});
  }
  newReport(id:number){if(this.state.drafts[id]?.phase==='saved')this.patch(id,{phase:'editing',message:'',pending:null});}
  async submit(problem:CodingProblem){
    if(!this.current())return;
    if(!this.state.drafts[problem.id])this.edit(problem,{});
    const draft=this.state.drafts[problem.id];
    if(draft.phase!=='editing')return;
    const seconds=draft.seconds.trim()===''?null:Number(draft.seconds);
    if(!outcomes.includes(draft.outcome)||(seconds!==null&&(!Number.isSafeInteger(seconds)||seconds<0))){
      this.patch(problem.id,{message:'Choose an outcome and enter whole seconds of zero or more, or leave time blank.'});return;
    }
    const payload=Object.freeze({outcome:draft.outcome,solving_time_seconds:seconds});
    this.patch(problem.id,{phase:'sending',pending:payload,message:''});
    try{
      const record=await this.session.recordCodingOutcome(problem.id,payload);
      if(!this.current())return;
      if(record.resource_id!==problem.id||record.topic_id!==problem.topic_id||record.outcome!==payload.outcome||
        record.solving_time_seconds!==payload.solving_time_seconds||record.verified||record.completion_source!=='self_reported') throw new ApiError(502,'Unexpected confirmation');
      this.patch(problem.id,{phase:'saved',pending:null,message:`Saved self-reported, unverified outcome (record ${record.id}).`});
      this.set({...this.state,revision:this.state.revision+1});
    }catch(error){
      if(!this.current())return;
      if(error instanceof ApiError&&[404,422].includes(error.status)){
        this.patch(problem.id,{phase:'editing',pending:null,message:error.status===422?'The report was rejected. Check the outcome and whole non-negative seconds.':'This problem is unavailable. Your report was not saved.'});
      }else this.patch(problem.id,{phase:'uncertain',message:'Delivery is uncertain; the outcome may already be saved. This report is paused for this session. Refresh history without sending again. A similar history entry cannot prove delivery.'});
    }
  }
}
const Context=createContext<CodingWorkspace|null>(null);
export function CodingProvider({session,studentId,children}:{session:StudentSession;studentId:number;children:ReactNode}){
  const [workspace]=useState(()=>new CodingWorkspace(session,studentId));
  useEffect(()=>{const generation=session.getSnapshot().generation;return session.subscribe(()=>{if(session.getSnapshot().generation!==generation)workspace.clear();});},[session,workspace]);
  return <Context.Provider value={workspace}>{children}</Context.Provider>;
}
export function useCoding(){const workspace=useContext(Context);if(!workspace)throw new Error('Missing coding scope');return {workspace,state:useSyncExternalStore(workspace.subscribe,workspace.getSnapshot)};}
