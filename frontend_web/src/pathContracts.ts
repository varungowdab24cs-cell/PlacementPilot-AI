export interface PathItem {
  id: number; topic_id: number; topic_name: string; title: string; activity_type: string;
  difficulty: string; rationale: string; position: number; status: string;
  practice_state: 'not_started' | 'in_progress' | 'completed'; attempt_id: number | null;
  result_attempt_id: number | null; available_questions: number; unavailable_reason: string | null;
}
export interface LearningPath {
  id: number; title: string; status: string; completed_items: number; total_items: number; progress: number; items: PathItem[];
}
export interface LearningLink { id: number; topic_id: number; title: string; provider: string; url: string; description: string }
function record(value: unknown): Record<string, any> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid response');
  return value as Record<string, any>;
}
const positive = (v: unknown) => Number.isSafeInteger(v) && Number(v) > 0;
const text = (v: unknown) => typeof v === 'string' && Boolean(v.trim());
export function learningPath(value: unknown): LearningPath {
  const p = record(value);
  if (!positive(p.id) || !text(p.title) || p.status !== 'active' || !Array.isArray(p.items) ||
      !Number.isInteger(p.completed_items) || p.completed_items < 0 || p.total_items !== p.items.length ||
      p.completed_items > p.total_items || typeof p.progress !== 'number' || !Number.isFinite(p.progress) || p.progress < 0 || p.progress > 100) throw new Error('Invalid path');
  const items = p.items.map((value: unknown) => {
    const i = record(value);
    if (!positive(i.id) || !positive(i.topic_id) || !['topic_name','title','activity_type','difficulty','rationale','status'].every(k => text(i[k])) ||
        !Number.isInteger(i.position) || !Number.isInteger(i.available_questions) || i.available_questions < 0 ||
        !['not_started','in_progress','completed'].includes(i.practice_state) ||
        (i.unavailable_reason !== null && !text(i.unavailable_reason)) ||
        (i.attempt_id !== null && !positive(i.attempt_id)) || (i.result_attempt_id !== null && !positive(i.result_attempt_id)) ||
        (i.practice_state === 'in_progress' && (!positive(i.attempt_id) || i.result_attempt_id !== null)) ||
        (i.practice_state === 'completed' && (!positive(i.attempt_id) || i.result_attempt_id !== i.attempt_id)) ||
        (i.practice_state === 'not_started' && (i.attempt_id !== null || i.result_attempt_id !== null))) throw new Error('Invalid activity');
    return { id:i.id, topic_id:i.topic_id, topic_name:i.topic_name, title:i.title, activity_type:i.activity_type,
      difficulty:i.difficulty, rationale:i.rationale, position:i.position, status:i.status, practice_state:i.practice_state,
      attempt_id:i.attempt_id, result_attempt_id:i.result_attempt_id, available_questions:i.available_questions,
      unavailable_reason:i.unavailable_reason } as PathItem;
  });
  if (new Set(items.map((i: PathItem) => i.id)).size !== items.length) throw new Error('Duplicate activities');
  return { id:p.id, title:p.title, status:p.status, completed_items:p.completed_items, total_items:p.total_items, progress:p.progress, items };
}
export function learningLinks(value: unknown): LearningLink[] {
  if (!Array.isArray(value)) throw new Error('Invalid resources');
  return value.map(value => {
    const r = record(value);
    if (!positive(r.id) || !positive(r.topic_id) || !['title','provider','description','url'].every(k => text(r[k])) || r.resource_type !== 'learning_link') throw new Error('Invalid resource');
    const url = new URL(r.url);
    if (!['http:','https:'].includes(url.protocol) || url.username || url.password || /[\s\\\u0000-\u001f]/.test(r.url)) throw new Error('Unsafe link');
    return { id:r.id, topic_id:r.topic_id, title:r.title, provider:r.provider, description:r.description, url:r.url };
  });
}
