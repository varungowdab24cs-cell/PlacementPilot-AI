import { mastery, type Mastery } from './contracts';

export interface AnalyticsTopic {
  topic_id: number; accuracy: number | null; consistency: number | null; practice_completion: number | null;
}
export interface AnalyticsMastery extends Mastery { topics: (Mastery['topics'][number] & AnalyticsTopic)[] }
export interface StudentAnalytics {
  pre_test_score: number | null; post_test_score: number | null;
  assessment_history: { attempt_id: number; assessment_id: number; assessment_title: string; phase: 'pre' | 'post' | null;
    score: number | null; answered_questions: number; total_questions: number; completion_rate: number | null; completed_at: string }[];
  topic_mastery_history: { topic_id: number; topic_name: string; score: number | null; is_sufficient: boolean; assessment_count: number; recorded_at: string }[];
}
function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid analytics');
  return value as Record<string, unknown>;
}
function count(v: unknown) { if (typeof v !== 'number' || !Number.isSafeInteger(v) || v < 0) throw new Error('Invalid count'); }
function percent(v: unknown) { if (v !== null && (typeof v !== 'number' || !Number.isFinite(v) || v < 0 || v > 100)) throw new Error('Invalid percentage'); }
function text(v: unknown): asserts v is string { if (typeof v !== 'string') throw new Error('Invalid text'); }
function date(v: unknown) { text(v); if (!Number.isFinite(Date.parse(v))) throw new Error('Invalid date'); }
export function analyticsMastery(value: unknown): AnalyticsMastery {
  const result = mastery(value);
  for (const topic of result.topics) {
    const t = object(topic);
    for (const key of ['accuracy', 'consistency', 'practice_completion']) percent(t[key]);
  }
  return result as AnalyticsMastery;
}
export function studentAnalytics(value: unknown): StudentAnalytics {
  const v = object(value); percent(v.pre_test_score); percent(v.post_test_score);
  if (!Array.isArray(v.assessment_history) || !Array.isArray(v.topic_mastery_history)) throw new Error('Invalid history');
  for (const row of v.assessment_history) {
    const r = object(row); count(r.attempt_id); count(r.assessment_id); text(r.assessment_title);
    if (r.phase !== null && r.phase !== 'pre' && r.phase !== 'post') throw new Error('Invalid phase');
    percent(r.score); percent(r.completion_rate); count(r.answered_questions); count(r.total_questions); date(r.completed_at);
    if (Number(r.answered_questions) > Number(r.total_questions)) throw new Error('Invalid coverage');
  }
  for (const row of v.topic_mastery_history) {
    const r = object(row); count(r.topic_id); text(r.topic_name); percent(r.score); count(r.assessment_count); date(r.recorded_at);
    if (typeof r.is_sufficient !== 'boolean') throw new Error('Invalid evidence');
  }
  return v as unknown as StudentAnalytics;
}
