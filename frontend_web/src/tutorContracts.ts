export const tutorModes=['concept','hint','aptitude','programming'] as const;
export type TutorMode=typeof tutorModes[number];
export interface Conversation {id:number;title:string|null;created_at:string;updated_at:string}
export interface ChatMessage {id:number;session_id:number;role:'user'|'assistant';content:string;created_at:string}
export interface TutorPayload {readonly message:string;readonly mode:TutorMode}
export interface TutorReply {session_id:number;user_message_id:number;assistant_message_id:number;answer:string;created_at:string;suggested_actions:string[]}
function obj(v:unknown):Record<string,any>{if(!v||typeof v!=='object'||Array.isArray(v))throw new Error('Invalid response');return v as Record<string,any>;}
const id=(v:unknown)=>Number.isSafeInteger(v)&&Number(v)>0;
const date=(v:unknown)=>typeof v==='string'&&Number.isFinite(Date.parse(v));
function rows<T extends {id:number}>(v:unknown,parse:(v:unknown)=>T):T[]{
  if(!Array.isArray(v))throw new Error('Invalid list');const result=v.map(parse);
  if(new Set(result.map(r=>r.id)).size!==result.length)throw new Error('Duplicate identifiers');return result;
}
export function conversation(value:unknown):Conversation{
  const v=obj(value);if(!id(v.id)||(v.title!==null&&typeof v.title!=='string')||!date(v.created_at)||!date(v.updated_at))throw new Error('Invalid conversation');
  return {id:v.id,title:v.title,created_at:v.created_at,updated_at:v.updated_at};
}
export const conversations=(v:unknown)=>rows(v,conversation);
export function chatMessages(value:unknown,sessionId:number):ChatMessage[]{
  return rows(value,value=>{const v=obj(value);
    if(!id(v.id)||v.session_id!==sessionId||!['user','assistant'].includes(v.role)||typeof v.content!=='string'||!date(v.created_at))throw new Error('Invalid history');
    return {id:v.id,session_id:v.session_id,role:v.role,content:v.content,created_at:v.created_at};
  });
}
export function tutorReply(value:unknown):TutorReply{
  const v=obj(value);
  if(!id(v.session_id)||!id(v.user_message_id)||!id(v.assistant_message_id)||v.user_message_id===v.assistant_message_id||typeof v.answer!=='string'||!v.answer.trim()||!date(v.created_at)||!Array.isArray(v.suggested_actions)||v.suggested_actions.some((s:unknown)=>typeof s!=='string'))throw new Error('Invalid reply');
  return {session_id:v.session_id,user_message_id:v.user_message_id,assistant_message_id:v.assistant_message_id,answer:v.answer,created_at:v.created_at,suggested_actions:[...v.suggested_actions]};
}
