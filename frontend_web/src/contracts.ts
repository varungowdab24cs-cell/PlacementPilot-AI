// These are transport contracts only. Scoring and metric calculations stay in FastAPI.
export interface Profile {
  id: number; full_name: string; email: string; created_at: string; updated_at: string;
  department: string | null; semester: number | null; programming_language_preference: string | null;
  target_company_categories: string[]; preparation_goals: string | null;
}
export type ProfileUpdate = Pick<Profile, 'full_name' | 'department' | 'semester' |
  'programming_language_preference' | 'target_company_categories' | 'preparation_goals'>;
export interface TopicMastery {
  topic_id: number; topic_name: string; mastery_score: number | null; mastery_level: string;
  assessment_count: number; is_sufficient: boolean;
}
export interface Mastery {
  observed_accuracy: number | null; correct_answers: number; assessed_questions: number;
  completed_attempts: number; assessed_topics: number; available_topics: number;
  completed_mcq_activities: number; overall_score: number | null; classified_topics: number;
  topics: TopicMastery[];
}
export interface RecentResult {
  attempt_id: number; assessment_id: number; assessment_title: string;
  score: number | null; answered_questions: number; completed_at: string;
}
export interface Recommendation {
  id: number; topic_id: number; topic_name: string; title: string;
  activity_type: string; difficulty: string; rationale: string; status: string; created_at: string;
}
type ObjectValue = Record<string, unknown>;
function object(value: unknown): ObjectValue {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid response');
  return value as ObjectValue;
}
function string(value: unknown): asserts value is string {
  if (typeof value !== 'string') throw new Error('Invalid response');
}
function count(value: unknown): asserts value is number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) throw new Error('Invalid response');
}
function percent(value: unknown) {
  if (value !== null && (typeof value !== 'number' || !Number.isFinite(value) || value < 0 || value > 100)) throw new Error('Invalid response');
}
function strings(value: unknown): asserts value is string[] {
  if (!Array.isArray(value) || value.some(v => typeof v !== 'string')) throw new Error('Invalid response');
}
function timestamp(value: unknown) {
  string(value);
  if (!Number.isFinite(Date.parse(value))) throw new Error('Invalid response');
}
export function profile(value: unknown): Profile {
  const v = object(value); count(v.id);
  for (const k of ['full_name', 'email']) string(v[k]);
  for (const k of ['department', 'programming_language_preference', 'preparation_goals']) if (v[k] !== null) string(v[k]);
  if (v.semester !== null) count(v.semester);
  strings(v.target_company_categories); timestamp(v.created_at); timestamp(v.updated_at);
  return v as unknown as Profile;
}
export function loginToken(value: unknown) {
  const v = object(value); string(v.access_token); count(v.expires_in);
  if (!v.access_token || v.token_type !== 'bearer' || v.expires_in < 1 || v.expires_in > 86400) throw new Error('Invalid response');
  return { token: v.access_token, expiresIn: v.expires_in };
}
export function mastery(value: unknown): Mastery {
  const v = object(value);
  for (const k of ['correct_answers', 'assessed_questions', 'completed_attempts', 'assessed_topics', 'available_topics', 'completed_mcq_activities', 'classified_topics']) count(v[k]);
  percent(v.observed_accuracy); percent(v.overall_score);
  if (!Array.isArray(v.topics)) throw new Error('Invalid response');
  for (const topic of v.topics) {
    const t = object(topic); count(t.topic_id); count(t.assessment_count);
    string(t.topic_name); string(t.mastery_level); percent(t.mastery_score);
    if (typeof t.is_sufficient !== 'boolean') throw new Error('Invalid response');
  }
  return v as unknown as Mastery;
}
export function recentResults(value: unknown): RecentResult[] {
  if (!Array.isArray(value)) throw new Error('Invalid response');
  for (const row of value) {
    const r = object(row); count(r.attempt_id); count(r.assessment_id); string(r.assessment_title);
    percent(r.score); count(r.answered_questions); timestamp(r.completed_at);
  }
  return value;
}
export function recommendations(value: unknown): Recommendation[] {
  if (!Array.isArray(value)) throw new Error('Invalid response');
  for (const row of value) {
    const r = object(row); count(r.id); count(r.topic_id);
    for (const k of ['topic_name', 'title', 'activity_type', 'difficulty', 'rationale', 'status']) string(r[k]);
    timestamp(r.created_at);
  }
  return value;
}
