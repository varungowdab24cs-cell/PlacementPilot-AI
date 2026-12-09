export type Difficulty = 'easy' | 'medium' | 'hard';
export interface Subject { id: number; name: string }
export interface Topic extends Subject { subject_id: number; prerequisite_topic_id?: number | null }
export interface SafeQuestion {
  id: number; topic_id: number; prompt: string; question_type: 'mcq'; difficulty: Difficulty; options: string[];
  estimated_solving_time_seconds: number;
}
export interface StartedAttempt { attempt_id: number; assessment_id: number; started_at: string; questions: SafeQuestion[] }
export interface OwnedAttempt extends StartedAttempt {
  status: 'in_progress' | 'completed'; completed_at: string | null;
  learning_path_item_id: number | null; result_attempt_id: number | null;
}
export interface AnswerReview {
  question_id: number; prompt: string; options: string[]; selected_answer: string | null;
  correct_answer: string; explanation: string | null; is_correct: boolean;
}
export interface AssessmentResult {
  attempt_id: number; assessment_id: number; score: number; total_questions: number; answered_questions: number;
  completed_at: string; answers: AnswerReview[];
  topic_performance: { topic_id: number; topic_name: string; total_questions: number; answered_questions: number; correct_answers: number; score: number }[];
}
export interface Submission { readonly answers: readonly { readonly question_id: number; readonly selected_answer: string }[] }
function obj(value: unknown): Record<string, any> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid response');
  return value as Record<string, any>;
}
function id(value: unknown): asserts value is number { if (!Number.isSafeInteger(value) || (value as number) < 1) throw new Error('Invalid identifier'); }
function count(value: unknown) { if (!Number.isSafeInteger(value) || (value as number) < 0) throw new Error('Invalid count'); }
function text(value: unknown): asserts value is string { if (typeof value !== 'string' || !value.trim()) throw new Error('Invalid text'); }
function date(value: unknown) { text(value); if (!Number.isFinite(Date.parse(value))) throw new Error('Invalid date'); }
function options(value: unknown): asserts value is string[] {
  if (!Array.isArray(value) || value.length < 2 || value.length > 10 || new Set(value).size !== value.length) throw new Error('Invalid options');
  value.forEach(text);
}
function unique(values: number[]) { if (new Set(values).size !== values.length) throw new Error('Repeated identifiers'); }
export function subjects(value: unknown): Subject[] {
  if (!Array.isArray(value)) throw new Error('Invalid subjects');
  const rows = value.map(row => { const v = obj(row); id(v.id); text(v.name); return { id: v.id, name: v.name }; });
  unique(rows.map(r => r.id)); return rows;
}
export function topics(value: unknown): Topic[] {
  subjects(value);
  return (value as unknown[]).map(row => {
    const v = obj(row); id(v.subject_id);
    if (v.prerequisite_topic_id !== undefined && v.prerequisite_topic_id !== null) id(v.prerequisite_topic_id);
    return { id: v.id, name: v.name, subject_id: v.subject_id, prerequisite_topic_id: v.prerequisite_topic_id };
  });
}
export function safeQuestions(value: unknown): SafeQuestion[] {
  if (!Array.isArray(value)) throw new Error('Invalid questions');
  const rows = value.map(row => {
    const v = obj(row); id(v.id); id(v.topic_id); text(v.prompt); options(v.options);
    if (v.question_type !== 'mcq' || !['easy','medium','hard'].includes(v.difficulty)) throw new Error('Invalid question');
    id(v.estimated_solving_time_seconds);
    // Project the safe contract explicitly: never carry answer fields into a draft.
    return { id: v.id, topic_id: v.topic_id, prompt: v.prompt, question_type: 'mcq' as const,
      difficulty: v.difficulty as Difficulty, options: [...v.options], estimated_solving_time_seconds: v.estimated_solving_time_seconds };
  });
  unique(rows.map(r => r.id)); return rows;
}
export function startedAttempt(value: unknown): StartedAttempt {
  const v = obj(value); id(v.attempt_id); id(v.assessment_id); date(v.started_at);
  const questions = safeQuestions(v.questions); if (!questions.length) throw new Error('Empty attempt');
  return { attempt_id: v.attempt_id, assessment_id: v.assessment_id, started_at: v.started_at, questions };
}
export function ownedAttempt(value: unknown): OwnedAttempt {
  const base = startedAttempt(value); const v = obj(value);
  if (!['completed','in_progress'].includes(v.status)) throw new Error('Invalid attempt');
  if (v.completed_at !== null) date(v.completed_at);
  if (v.learning_path_item_id !== null) id(v.learning_path_item_id);
  if (v.result_attempt_id !== null) id(v.result_attempt_id);
  if (v.status === 'completed' && (v.completed_at === null || v.result_attempt_id !== base.attempt_id)) throw new Error('Invalid completed attempt');
  if (v.status === 'in_progress' && (v.completed_at !== null || v.result_attempt_id !== null)) throw new Error('Invalid incomplete attempt');
  return { ...base, status: v.status, completed_at: v.completed_at, learning_path_item_id: v.learning_path_item_id, result_attempt_id: v.result_attempt_id };
}
export function assessmentDefinition(value: unknown): { id: number; question_count: number } {
  const v = obj(value); id(v.id); id(v.question_count); return { id: v.id, question_count: v.question_count };
}

export interface CurriculumBenchmark {
  id: number;
  title: string;
  phase: 'benchmark' | 'reassessment';
  question_count: number;
}

export function curriculumBenchmarks(value: unknown): CurriculumBenchmark[] {
  if (!Array.isArray(value)) throw new Error('Invalid curriculum forms');
  const forms = value.map((row: unknown): CurriculumBenchmark => {
    const v = obj(row); id(v.id); id(v.question_count); text(v.title);
    if (v.phase !== 'benchmark' && v.phase !== 'reassessment') throw new Error('Invalid curriculum phase');
    return { id: v.id, title: v.title, phase: v.phase, question_count: v.question_count };
  });
  unique(forms.map(form => form.id));
  if (new Set(forms.map(form => form.phase)).size !== forms.length) throw new Error('Duplicate curriculum phase');
  return forms;
}
export function assessmentResult(value: unknown): AssessmentResult {
  const v = obj(value); id(v.attempt_id); id(v.assessment_id); id(v.total_questions); count(v.answered_questions); date(v.completed_at);
  if (typeof v.score !== 'number' || !Number.isFinite(v.score) || v.score < 0 || v.score > 100 || v.answered_questions > v.total_questions || !Array.isArray(v.answers) || v.answers.length !== v.total_questions) throw new Error('Invalid result');
  const answers = v.answers.map((answer: unknown) => {
    const a = obj(answer); id(a.question_id); text(a.prompt); options(a.options); text(a.correct_answer);
    if (a.selected_answer !== null) text(a.selected_answer);
    if (a.explanation !== null && typeof a.explanation !== 'string') throw new Error('Invalid explanation');
    if (typeof a.is_correct !== 'boolean') throw new Error('Invalid answer result');
    return { question_id: a.question_id, prompt: a.prompt, options: [...a.options], selected_answer: a.selected_answer,
      correct_answer: a.correct_answer, explanation: a.explanation, is_correct: a.is_correct } as AnswerReview;
  });
  unique(answers.map((a: AnswerReview) => a.question_id));
  if (answers.filter((a: AnswerReview) => a.selected_answer !== null).length !== v.answered_questions) throw new Error('Invalid answer count');
  if (!Array.isArray(v.topic_performance)) throw new Error('Missing topic performance');
  const performance = v.topic_performance.map((row: unknown) => {
    const t = obj(row); id(t.topic_id); text(t.topic_name); id(t.total_questions); count(t.answered_questions); count(t.correct_answers);
    if (t.correct_answers > t.answered_questions || t.answered_questions > t.total_questions || typeof t.score !== 'number' || !Number.isFinite(t.score) || t.score < 0 || t.score > 100) throw new Error('Invalid topic performance');
    return { topic_id: t.topic_id, topic_name: t.topic_name, total_questions: t.total_questions,
      answered_questions: t.answered_questions, correct_answers: t.correct_answers, score: t.score };
  });
  if (performance.reduce((sum: number, t: { total_questions: number }) => sum + t.total_questions, 0) !== v.total_questions) throw new Error('Invalid assessed count');
  return { attempt_id: v.attempt_id, assessment_id: v.assessment_id, score: v.score, total_questions: v.total_questions,
    answered_questions: v.answered_questions, completed_at: v.completed_at, answers, topic_performance: performance };
}
export function retainSubmission(answers: Record<number, string>): Submission {
  // Structural normalization only. Backend owns answer comparison and scoring.
  return Object.freeze({ answers: Object.freeze(Object.entries(answers).sort(([a],[b]) => Number(a)-Number(b))
    .map(([question_id, selected_answer]) => Object.freeze({ question_id: Number(question_id), selected_answer }))) });
}
