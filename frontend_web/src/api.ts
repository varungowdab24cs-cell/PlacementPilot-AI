import { analyticsMastery, studentAnalytics } from './analyticsContracts';
import { conversation, conversations, chatMessages, tutorReply, type TutorPayload } from './tutorContracts';
import { codingProblems, codingProblem, codingRecord, codingHistory, codingStats, type OutcomePayload } from './codingContracts';
import { learningPath, learningLinks } from './pathContracts';
import { assessmentDefinition, assessmentResult, curriculumBenchmarks, ownedAttempt, startedAttempt, subjects, topics, safeQuestions, type Submission } from './assessmentContracts';
import { loginToken, mastery, profile, recentResults, recommendations, type ProfileUpdate } from './contracts';

export type Destination = '/analytics' | '/ai-tutor' | '/coding-practice' | '/learning-path' | '/dashboard' | '/profile' | '/assessments' | `/assessments?attempt=${number}` | `/assessments?result=${number}`;
export function safeDestination(value: unknown): Destination {
  if (value === '/analytics') return '/analytics';
  if (value === '/ai-tutor') return '/ai-tutor';
  if (value === '/coding-practice') return '/coding-practice';
  if (value === '/learning-path') return '/learning-path';
  if (value === '/profile' || value === '/assessments') return value;
  if (typeof value === 'string' && /^\/assessments\?(attempt|result)=[1-9]\d{0,14}$/.test(value)) return value as Destination;
  return '/dashboard';
}
export class ApiError extends Error {
  constructor(public status: number, message: string, public fields: Record<string, string> = {}) { super(message); }
}
export class NoRecommendedFocus extends ApiError {}
// Only these exact backend responses guarantee chat rollback; never expose raw details.
export class TutorFailure extends ApiError {}
const rolledBackTutorFailures:Record<string,string>={
  '503:AI tutoring is not configured':'AI tutoring is unavailable because it is not configured. Ask the maintainer to enable it.',
  '503:The AI tutoring provider is unavailable':'The tutoring service is unavailable or timed out. Try again later.',
  '502:The AI provider returned an invalid response':'The tutoring service returned an invalid reply. Try again later.',
  '429:AI request rate limit exceeded':'Too many tutoring requests. Wait before trying again.',
};
export const isCancelled = (error: unknown) => error instanceof DOMException && error.name === 'AbortError';
const cancelled = () => new DOMException('Request cancelled', 'AbortError');
const fieldNames = new Set(['full_name', 'email', 'password', 'department', 'semester',
  'programming_language_preference', 'target_company_categories', 'preparation_goals']);

function fieldErrors(body: unknown): Record<string, string> {
  if (!body || typeof body !== 'object' || !('detail' in body) || !Array.isArray(body.detail)) return {};
  const errors: Record<string, string> = {};
  for (const item of body.detail) {
    if (!item || !Array.isArray(item.loc)) continue;
    const key = item.loc.find((part: unknown) => typeof part === 'string' && fieldNames.has(part));
    if (!key) continue;
    const minimum = Number(item.ctx?.min_length ?? item.ctx?.ge);
    const maximum = Number(item.ctx?.max_length ?? item.ctx?.le);
    errors[key] = Number.isFinite(minimum) ? `Must be at least ${minimum}.` :
      Number.isFinite(maximum) ? `Must be at most ${maximum}.` : 'Please check this value.';
  }
  return errors;
}

// Session generation protects against late responses even when a transport ignores abort.
// No token, student response, or draft is written to any browser storage.
export class StudentSession {
  private token: string | null = null;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private listeners = new Set<() => void>();
  private requests = new Set<AbortController>();
  private snapshot: { authenticated: boolean; generation: number; notice: string; ended: 'logout' | 'expired' | null } = { authenticated: false, generation: 0, notice: '', ended: null };
  subscribe = (callback: () => void) => { this.listeners.add(callback); return () => { this.listeners.delete(callback); }; };
  getSnapshot = () => this.snapshot;
  private reset(notice: string, ended: 'logout' | 'expired' | null = null) {
    clearTimeout(this.timer);
    for (const request of this.requests) request.abort();
    this.requests.clear(); this.token = null;
    this.snapshot = { authenticated: false, generation: this.snapshot.generation + 1, notice, ended };
  }
  private notify() { for (const listener of this.listeners) listener(); }
  authenticate(token: string, expiresIn: number) {
    this.reset(''); this.token = token;
    this.snapshot = { ...this.snapshot, authenticated: true };
    this.timer = setTimeout(() => this.expire(), expiresIn * 1000);
    this.notify();
  }
  logout() { this.reset('You signed out.', 'logout'); this.notify(); }
  expire() { this.reset('Your session expired. Sign in again to continue.', 'expired'); this.notify(); }
  cancelPending() { for (const request of this.requests) request.abort(); }
  async request<T>(path: string, parse: (value: unknown) => T, options: {
    method?: 'POST' | 'PATCH'; body?: unknown; signal?: AbortSignal; public?: boolean;
  } = {}): Promise<T> {
    const generation = this.snapshot.generation;
    if (!options.public && !this.token) throw cancelled();
    const controller = new AbortController();
    const abort = () => controller.abort();
    options.signal?.addEventListener('abort', abort, { once: true });
    if (options.signal?.aborted) controller.abort();
    this.requests.add(controller);
    let timedOut = false;
    const timer = setTimeout(() => { timedOut = true; controller.abort(); }, 15000);
    const current = () => generation === this.snapshot.generation && !options.signal?.aborted;
    try {
      const response = await fetch(`/api${path}`, {
        method: options.method || 'GET', body: options.body === undefined ? undefined : JSON.stringify(options.body),
        headers: { Accept: 'application/json', ...(options.body === undefined ? {} : { 'Content-Type': 'application/json' }),
          ...(!options.public && this.token ? { Authorization: `Bearer ${this.token}` } : {}) },
        signal: controller.signal, credentials: 'omit', cache: 'no-store',
      });
      if (!current() || controller.signal.aborted) throw cancelled();
      if (response.status === 401) {
        if (!options.public) { this.expire(); throw cancelled(); }
        throw new ApiError(401, 'Email or password is incorrect.');
      }
      let body: unknown;
      try { body = await response.json(); } catch { throw new ApiError(502, 'The server returned an unreadable response.'); }
      if (!current() || controller.signal.aborted) throw cancelled();
      if (!response.ok) {
        if (path === '/adaptive/learning-path' && response.status === 404 &&
            body && typeof body === 'object' && 'detail' in body && body.detail ===
            'No current recommended focus. Saved results remain available; this does not establish proficiency across all topics.') {
          throw new NoRecommendedFocus(404, 'No current recommended focus. Saved results remain available; this does not establish proficiency across all topics.');
        }
        if (options.method==='POST' && /^\/chat\/sessions\/\d+\/messages$/.test(path)) {
          const detail=body && typeof body==='object' && 'detail' in body && typeof body.detail==='string' ? body.detail : '';
          const known=rolledBackTutorFailures[`${response.status}:${detail}`];
          if (known) throw new TutorFailure(response.status,known);
        }

        const message = response.status === 422 ? (path.startsWith('/dsa/') ? 'The coding request was rejected. Check your outcome and reported seconds.' : path.startsWith('/assessments') ? 'The assessment request was rejected. Check the selection or refresh the safe attempt content.' : 'Please check the highlighted fields.') :
          response.status === 409 ? (path === '/auth/register' ? 'An account with this email already exists.' :
            path.startsWith('/adaptive/learning-path') ? 'This path may be superseded, already completed, or its questions unavailable. Refresh the current learning path.' :
            path.endsWith('/result') ? 'A complete saved result is not available yet.' : 'This attempt conflicts with the request or is no longer available in its current state. Check its saved result.') :
          response.status === 404 ? 'The requested content is unavailable or is not owned by this account.' :
          response.status >= 500 ? 'The service is temporarily unavailable. Please try again later.' : 'The request could not be completed.';
        throw new ApiError(response.status, message, response.status === 422 ? fieldErrors(body) : {});
      }
      try { return parse(body); } catch { throw new ApiError(502, 'The server returned unexpected data. Please refresh or contact support.'); }
    } catch (error) {
      if (!current()) throw cancelled();
      if (timedOut) throw new ApiError(0, options.method ? 'The request timed out. It may have been saved; check before sending again.' : 'The request timed out. Please try again.');
      if (controller.signal.aborted) throw cancelled();
      if (error instanceof ApiError) throw error;
      throw new ApiError(0, options.method ? 'The request could not be confirmed. Check whether it was saved before sending again.' : 'Unable to reach the service. Please try again.');
    } finally {
      clearTimeout(timer); this.requests.delete(controller);
      options.signal?.removeEventListener('abort', abort);
    }
  }
  login(email: string, password: string, signal: AbortSignal) {
    return this.request('/auth/login', loginToken, { method: 'POST', body: { email, password }, public: true, signal });
  }
  register(body: { full_name: string; email: string; password: string }, signal: AbortSignal) {
    return this.request('/auth/register', profile, { method: 'POST', body, public: true, signal });
  }
  profile(signal: AbortSignal) { return this.request('/students/me', profile, { signal }); }
  updateProfile(body: ProfileUpdate, signal: AbortSignal) {
    return this.request('/students/me', profile, { method: 'PATCH', body, signal });
  }
  analyticsMastery(signal: AbortSignal) { return this.request('/adaptive/mastery', analyticsMastery, { signal }); }
  studentAnalytics(signal: AbortSignal) { return this.request('/research/student-analytics', studentAnalytics, { signal }); }
  mastery(signal: AbortSignal) { return this.request('/adaptive/mastery', mastery, { signal }); }
  history(signal: AbortSignal) { return this.request('/assessments/history', recentResults, { signal }); }
  curriculumBenchmarks(signal: AbortSignal) { return this.request('/assessments/curriculum', curriculumBenchmarks, { signal }); }
  subjects(signal: AbortSignal) { return this.request('/subjects', subjects, { signal }); }
  learningTopics(signal: AbortSignal) { return this.request('/topics', topics, { signal }); }
  topics(subjectId: number, signal: AbortSignal) { return this.request(`/topics?subject_id=${subjectId}`, topics, { signal }); }
  questions(filters: { subject_id: number; topic_id?: number; difficulty?: string }, signal: AbortSignal) {
    const query = new URLSearchParams(Object.entries(filters).map(([key,value]) => [key,String(value)]));
    return this.request(`/questions?${query}`, safeQuestions, { signal });
  }
  createAssessment(body: { subject_id: number; title: string; question_ids: number[] }) {
    return this.request('/assessments', assessmentDefinition, { method: 'POST', body });
  }
  startAssessment(id: number) { return this.request(`/assessments/${id}/start`, startedAttempt, { method: 'POST' }); }
  attempt(id: number) { return this.request(`/assessments/attempts/${id}`, ownedAttempt); }
  result(id: number) { return this.request(`/assessments/attempts/${id}/result`, assessmentResult); }
  submitAssessment(id: number, body: Submission) { return this.request(`/assessments/${id}/submit`, assessmentResult, { method: 'POST', body }); }
  learningPath(signal?: AbortSignal) { return this.request('/adaptive/learning-path', learningPath, { signal }); }
  learningLinks(topicId: number, signal: AbortSignal) { return this.request(`/topics/${topicId}/resources`, learningLinks, { signal }); }
  startPractice(itemId: number) { return this.request(`/adaptive/learning-path/items/${itemId}/start`, startedAttempt, { method: 'POST' }); }
  codingCatalog(signal: AbortSignal) { return this.request('/dsa/problems', v=>codingProblems(v).filter(p=>p.platform!=='codeforces'), { signal }); }
  codingProblem(id: number, signal: AbortSignal) { return this.request(`/dsa/problems/${id}`, codingProblem, { signal }); }
  codingRecommendations(filters: { platform?: string; topic_id?: number; difficulty?: string }, signal: AbortSignal) {
    const query=new URLSearchParams({limit:'30',...Object.fromEntries(Object.entries(filters).map(([k,v])=>[k,String(v)]))});
    return this.request(`/dsa/problems/recommendations?${query}`, v=>codingProblems(v).filter(p=>p.platform!=='codeforces'), { signal });
  }
  codingHistory(signal: AbortSignal) { return this.request('/dsa/practice/history', codingHistory, { signal }); }
  codingStats(signal: AbortSignal) { return this.request('/dsa/practice/stats', codingStats, { signal }); }
  recordCodingOutcome(id: number, body: OutcomePayload) { return this.request(`/dsa/problems/${id}/attempts`, codingRecord, { method:'POST',body }); }
  conversations(signal: AbortSignal) { return this.request('/chat/sessions', conversations, { signal }); }
  createConversation() { return this.request('/chat/sessions', conversation, { method:'POST',body:{title:'Placement tutoring'} }); }
  tutorMessages(id: number, signal: AbortSignal) { return this.request(`/chat/sessions/${id}/messages`, v=>chatMessages(v,id), { signal }); }
  sendTutorMessage(id: number, body: TutorPayload) { return this.request(`/chat/sessions/${id}/messages`, tutorReply, { method:'POST',body }); }
  recommendations(signal: AbortSignal) { return this.request('/adaptive/recommendations', recommendations, { signal }); }
}
