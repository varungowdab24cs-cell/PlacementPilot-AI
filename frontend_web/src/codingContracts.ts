import { safeExternalLink } from './components';

export const platforms = ['leetcode','codechef','codeforces'] as const;
export const discoveryPlatforms = ['leetcode','codechef'] as const;
export const outcomes = ['attempted','solved','need_help','skipped'] as const;
export type Outcome = typeof outcomes[number];
export interface CodingProblem {
  id:number; title:string; platform:typeof platforms[number]; topic_id:number; topic_name:string;
  subject_id:number; subject_name:string; difficulty:'easy'|'medium'|'hard'; official_url:string;
  description:string|null; difficulty_source:'platform_label'|'editorial'|'legacy_unspecified';
  platform_difficulty:string|null; verification_status:string|null; verified_on:string|null;
  recommendation_reason:string|null; preferred_difficulty:'easy'|'medium'|'hard'|null;
  coverage_fallback:boolean; self_reported_solved:boolean;
}
export interface CodingRecord {
  id:number; resource_id:number; topic_id:number; outcome:Outcome; solving_time_seconds:number|null;
  completion_source:'self_reported'|'verified'; verified:boolean; created_at:string;
}
export interface CodingStats {
  attempted:number; solved:number; need_help:number; skipped:number; self_reported_count:number;
  verified_count:number; average_solving_time_seconds:number|null;
}
export interface OutcomePayload { readonly outcome:Outcome; readonly solving_time_seconds:number|null }
function obj(v:unknown):Record<string,any> { if (!v || typeof v!=='object' || Array.isArray(v)) throw new Error('Invalid response'); return v as Record<string,any>; }
const id=(v:unknown)=>Number.isSafeInteger(v)&&Number(v)>0;
const count=(v:unknown)=>Number.isSafeInteger(v)&&Number(v)>=0;
const text=(v:unknown)=>typeof v==='string'&&Boolean(v.trim());
const nullableText=(v:unknown)=>v===null||typeof v==='string';
export function codingProblem(value:unknown):CodingProblem {
  const v=obj(value);
  if (!id(v.id)||!id(v.topic_id)||!id(v.subject_id)||!['title','topic_name','subject_name'].every(k=>text(v[k]))||
    !platforms.includes(v.platform)||!['easy','medium','hard'].includes(v.difficulty)||!safeExternalLink(v.official_url)||/[\u0000-\u001f]/.test(v.official_url)||
    !['platform_label','editorial','legacy_unspecified'].includes(v.difficulty_source)||
    !['description','platform_difficulty','verification_status','recommendation_reason','verified_on'].every(k=>nullableText(v[k]))||
    (v.verified_on!==null&&!/^\d{4}-\d{2}-\d{2}$/.test(v.verified_on))||
    (v.preferred_difficulty!==null&&!['easy','medium','hard'].includes(v.preferred_difficulty))||
    typeof v.coverage_fallback!=='boolean'||typeof v.self_reported_solved!=='boolean') throw new Error('Invalid coding problem');
  return {id:v.id,title:v.title,platform:v.platform,topic_id:v.topic_id,topic_name:v.topic_name,subject_id:v.subject_id,subject_name:v.subject_name,
    difficulty:v.difficulty,official_url:v.official_url,description:v.description,difficulty_source:v.difficulty_source,platform_difficulty:v.platform_difficulty,
    verification_status:v.verification_status,verified_on:v.verified_on,recommendation_reason:v.recommendation_reason,
    preferred_difficulty:v.preferred_difficulty,coverage_fallback:v.coverage_fallback,self_reported_solved:v.self_reported_solved};
}
function list<T>(value:unknown,parse:(v:unknown)=>T):T[] { if (!Array.isArray(value)) throw new Error('Invalid list');return value.map(parse); }
export const codingProblems=(v:unknown)=>list(v,codingProblem);
export function codingRecord(value:unknown):CodingRecord {
  const v=obj(value);
  if (!id(v.id)||!id(v.resource_id)||!id(v.topic_id)||!outcomes.includes(v.outcome)||
    (v.solving_time_seconds!==null&&!count(v.solving_time_seconds))||!['self_reported','verified'].includes(v.completion_source)||
    typeof v.verified!=='boolean'||!text(v.created_at)||!Number.isFinite(Date.parse(v.created_at))) throw new Error('Invalid outcome record');
  return {id:v.id,resource_id:v.resource_id,topic_id:v.topic_id,outcome:v.outcome,solving_time_seconds:v.solving_time_seconds,
    completion_source:v.completion_source,verified:v.verified,created_at:v.created_at};
}
export const codingHistory=(v:unknown)=>list(v,codingRecord);
export function codingStats(value:unknown):CodingStats {
  const v=obj(value);
  if (!['attempted','solved','need_help','skipped','self_reported_count','verified_count'].every(k=>count(v[k]))||
    (v.average_solving_time_seconds!==null&&(typeof v.average_solving_time_seconds!=='number'||!Number.isFinite(v.average_solving_time_seconds)||v.average_solving_time_seconds<0))) throw new Error('Invalid statistics');
  return {attempted:v.attempted,solved:v.solved,need_help:v.need_help,skipped:v.skipped,self_reported_count:v.self_reported_count,
    verified_count:v.verified_count,average_solving_time_seconds:v.average_solving_time_seconds};
}
