import type { PathItem, LearningPath } from './pathContracts';
import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from 'react';
import { ApiError, StudentSession } from './api';
import { retainSubmission, type AssessmentResult, type CurriculumBenchmark, type StartedAttempt, type Submission } from './assessmentContracts';

type LaunchRequest = { form: CurriculumBenchmark } | {
  questionIds: number[]; create: () => Promise<{ id: number }>;
};

export interface AttemptDraft {
  practiceItemId: number | null; studentId: number; attempt: StartedAttempt; answers: Record<number, string>; position: number;
  pending: Submission | null; blocked: boolean; message: string; result?: AssessmentResult;
}
interface WorkspaceState {
  drafts: Record<number, AttemptDraft>; active: number | null; view: 'setup' | 'attempt' | 'result';
  resultPractice: boolean; uncertainPractice: number | null; result: AssessmentResult | null; busy: boolean; message: string; completionRevision: number;
  launch: { phase: 'idle' | 'creating' | 'starting' | 'uncertain'; assessmentId?: number; message?: string };
}
const initial = (): WorkspaceState => ({ drafts: {}, active: null, view: 'setup', result: null,
  resultPractice: false, uncertainPractice: null, busy: false, message: '', completionRevision: 0, launch: { phase: 'idle' } });

// Scoped to one authenticated student/generation, above routed pages. Navigation
// does not cancel a write or discard its retained payload. Session reset does.
export class AssessmentWorkspace {
  private state = initial(); private empty = initial(); private listeners = new Set<() => void>();
  private generation: number;
  constructor(private session: StudentSession, readonly studentId: number) { this.generation = session.getSnapshot().generation; }
  subscribe = (listener: () => void) => { this.listeners.add(listener); return () => { this.listeners.delete(listener); }; };
  getSnapshot = () => this.current() ? this.state : this.empty;
  clear() { this.state = initial(); this.listeners.forEach(fn => fn()); }
  private current() { return this.session.getSnapshot().authenticated && this.session.getSnapshot().generation === this.generation; }
  private set(patch: Partial<WorkspaceState>) { if (this.current()) { this.state = { ...this.state, ...patch }; this.listeners.forEach(fn => fn()); } }
  private patchDraft(id: number, patch: Partial<AttemptDraft>) {
    this.set({ drafts: { ...this.state.drafts, [id]: { ...this.state.drafts[id], ...patch } } });
  }
  setup() { this.set({ view: 'setup', message: '' }); }
  resetLaunch() { if (!this.state.busy) this.set({ launch: { phase: 'idle' }, message: '' }); }
  answer(id: number, questionId: number, option: string | null) {
    const draft = this.state.drafts[id];
    if (!draft || draft.studentId !== this.studentId || draft.pending || draft.result || this.state.busy) return;
    const question = draft.attempt.questions.find(q => q.id === questionId);
    if (!question || (option !== null && !question.options.includes(option))) return;
    const answers = { ...draft.answers };
    if (option === null) delete answers[questionId]; else answers[questionId] = option;
    this.patchDraft(id, { answers });
  }
  position(id: number, position: number) {
    const draft = this.state.drafts[id];
    if (draft && Number.isInteger(position) && position >= 0 && position < draft.attempt.questions.length) this.patchDraft(id, { position });
  }
  select(id: number) {
    const draft = this.state.drafts[id]; if (!draft) return;
    this.set({ active: id, view: draft.result ? 'result' : 'attempt', result: draft.result || null, resultPractice: draft.practiceItemId !== null, message: '' });
  }
  private remember(attempt: StartedAttempt, practiceItemId: number | null = null) {
    if (this.state.drafts[attempt.attempt_id]) { this.select(attempt.attempt_id); return; }
    this.set({ drafts: { ...this.state.drafts, [attempt.attempt_id]: { studentId: this.studentId,
      attempt, practiceItemId, answers: {}, position: 0, pending: null, blocked: false, message: '' } },
      active: attempt.attempt_id, view: 'attempt', result: null, resultPractice: practiceItemId !== null });
  }
  start(subjectId: number, title: string, questionIds: number[]) {
    const ids = [...questionIds];
    return this.launchAssessment({
      questionIds: ids,
      create: () => this.session.createAssessment({ subject_id: subjectId, title, question_ids: ids }),
    });
  }
  startCurriculum(form: CurriculumBenchmark) { return this.launchAssessment({ form }); }
  private async launchAssessment(request: LaunchRequest) {
    const count = 'form' in request ? request.form.question_count : request.questionIds.length;
    if (!this.current() || this.state.busy || this.state.launch.phase !== 'idle' || !count) return;
    let definitionId = 'form' in request ? request.form.id : undefined;
    this.set({ busy: true, message: '', launch: definitionId === undefined ?
      { phase: 'creating' } : { phase: 'starting', assessmentId: definitionId } });
    try {
      if ('create' in request) {
        const definition = await request.create();
        if (!this.current()) return;
        definitionId = definition.id;
        this.set({ launch: { phase: 'starting', assessmentId: definitionId } });
      }
      if (definitionId === undefined) throw new ApiError(502, 'Missing assessment definition.');
      const started = await this.session.startAssessment(definitionId);
      if (!this.current()) return;
      if (started.assessment_id !== definitionId || started.questions.length !== count ||
          ('questionIds' in request && started.questions.some(q => !request.questionIds.includes(q.id)))) {
        throw new ApiError(502, 'The started attempt did not match the requested question set.');
      }
      this.remember(started); this.set({ launch: { phase: 'idle' } });
    } catch (error) {
      if (!this.current()) return;
      const action = 'form' in request ? `Starting ${request.form.title.toLowerCase()}` :
        definitionId ? `Assessment definition ${definitionId} was created. Starting` : 'Creating';
      this.set({ launch: { phase: 'uncertain', assessmentId: definitionId,
        message: `${action} could not be confirmed. A write may already have succeeded. No automatic retry was made. Use a known attempt ID to resume; unfinished benchmark discovery is not available.` },
        message: error instanceof ApiError ? error.message : 'The operation was interrupted; its delivery is uncertain.' });
    } finally { this.set({ busy: false }); }
  }
  reconcilePractice(path: LearningPath) {
    // A successful persisted read is required before another launch after uncertainty.
    if (this.state.uncertainPractice !== null) this.set({ uncertainPractice: null,
      message: 'Practice state refreshed. Use the persisted Start, Resume, or Review action.' });
    return path;
  }
  async practice(item: PathItem) {
    if (!this.current() || this.state.busy || this.state.uncertainPractice !== null) return false;
    if (item.practice_state === 'completed' && item.result_attempt_id) {
      await this.review(item.result_attempt_id, true); return this.current() && this.state.view === 'result';
    }
    if (item.activity_type !== 'practice') { this.set({ message: 'This activity is not available as MCQ practice.' }); return false; }
    if (item.practice_state === 'in_progress' && item.attempt_id) {
      await this.resume(item.attempt_id, item);
      const draft = this.state.drafts[item.attempt_id];
      if (draft && draft.practiceItemId !== item.id) { this.set({ view:'setup', message:'The attempt does not match this path item.' }); return false; }
      return this.current() && this.state.active === item.attempt_id && Boolean((draft && draft.practiceItemId === item.id && this.state.view === 'attempt') || (this.state.view === 'result' && this.state.result?.attempt_id === item.attempt_id));
    }
    if (item.unavailable_reason || !item.available_questions) return false;
    this.set({ busy:true, message:'' });
    try {
      const started = await this.session.startPractice(item.id);
      const safe = await this.session.attempt(started.attempt_id);
      if (!this.current()) return false;
      if (safe.attempt_id !== started.attempt_id || safe.assessment_id !== started.assessment_id || safe.learning_path_item_id !== item.id ||
          safe.questions.some(q => q.topic_id !== item.topic_id || q.difficulty !== item.difficulty) ||
          safe.questions.map(q => q.id).join(',') !== started.questions.map(q => q.id).join(',')) throw new ApiError(409, 'Practice content does not match this path item.');
      if (safe.status === 'completed') { this.set({resultPractice:true}); this.saved(safe.attempt_id, await this.session.result(safe.attempt_id)); }
      else this.remember(safe, item.id);
      return this.current();
    } catch (error) {
      this.set({ uncertainPractice:item.id, message: `${error instanceof ApiError ? error.message : 'Practice launch could not be confirmed.'} Refresh the learning path before another action. No automatic write retry was made.` });
      return false;
    } finally { this.set({ busy:false }); }
  }
  async resume(id: number, expected?: PathItem) {
    if (!this.current() || this.state.busy || !Number.isSafeInteger(id) || id < 1) return;
    if (this.state.drafts[id]) {
      const draft = this.state.drafts[id];
      if (expected && (draft.practiceItemId !== expected.id || draft.attempt.questions.some(q => q.topic_id !== expected.topic_id || q.difficulty !== expected.difficulty))) {
        this.set({ message:'The saved draft does not match this path item.', view:'setup' }); return;
      }
      this.select(id); return;
    }
    this.set({ busy: true, message: '', view:'setup', result:null });
    try {
      const attempt = await this.session.attempt(id);
      if (!this.current()) return;
      if (attempt.attempt_id !== id) throw new ApiError(502, 'The safe response did not match the requested attempt.');
      if (expected && (attempt.learning_path_item_id !== expected.id || attempt.questions.some(q => q.topic_id !== expected.topic_id || q.difficulty !== expected.difficulty))) throw new ApiError(409, 'The attempt does not match this path item.');
      if (attempt.status === 'completed') {
        const result = await this.session.result(id); this.set({ resultPractice: attempt.learning_path_item_id !== null }); this.saved(id, result);
      } else {
        this.remember(attempt, attempt.learning_path_item_id);
        this.patchDraft(id, { message: 'Resumed the same owned attempt. Selections from a previous browser session were not retained. Questions use current catalog content.' });
      }
    } catch (error) { this.set({ message: error instanceof ApiError ? error.message : 'The attempt could not be retrieved. No new attempt was created.' }); }
    finally { this.set({ busy: false }); }
  }
  private saved(id: number, result: AssessmentResult, message = '') {
    if (!this.current()) return;
    const draft = this.state.drafts[id];
    if (result.attempt_id !== id || (draft && result.assessment_id !== draft.attempt.assessment_id)) throw new ApiError(502, 'Saved result identifiers did not match this attempt.');
    if (draft) this.patchDraft(id, { pending: null, result, message, blocked: false });
    this.set({ active: id, result, view: 'result', message,
      completionRevision: this.state.completionRevision + 1 });
  }
  async review(id: number, practice?: boolean) {
    if (!this.current() || this.state.busy || !Number.isSafeInteger(id) || id < 1) return;
    this.set({ busy: true, message: '', view: 'setup', result: null });
    try {
      const draft = this.state.drafts[id];
      const owned = practice === undefined && !draft ? await this.session.attempt(id) : null;
      if (owned && owned.attempt_id !== id) throw new ApiError(502, 'The safe response did not match the requested result.');
      this.set({ resultPractice: practice ?? (draft ? draft.practiceItemId !== null : Boolean(owned && owned.learning_path_item_id !== null)) });
      this.saved(id, await this.session.result(id));
    }
    catch (error) { this.set({ message: error instanceof ApiError ? error.message : 'The saved result could not be retrieved.' }); }
    finally { this.set({ busy: false }); }
  }
  async submit(id: number) {
    const draft = this.state.drafts[id];
    if (!this.current() || !draft || this.state.busy || draft.pending || draft.result) return;
    if (draft.practiceItemId !== null && draft.attempt.questions.some(q => draft.answers[q.id] === undefined)) {
      this.patchDraft(id, { message: 'Answer every practice question before submitting. Completion means finishing practice, not correctness or mastery.' }); return;
    }
    this.patchDraft(id, { pending: retainSubmission(draft.answers), message: '', blocked: false });
    await this.send(id);
  }
  async retry(id: number) { if (this.state.drafts[id]?.pending && !this.state.drafts[id].blocked) await this.send(id); }
  private async send(id: number) {
    const payload = this.state.drafts[id]?.pending;
    if (!this.current() || !payload || this.state.busy) return;
    this.set({ busy: true });
    try { this.saved(id, await this.session.submitAssessment(id, payload)); }
    catch (error) {
      if (!this.current()) return;
      const code = error instanceof ApiError ? error.status : 0;
      this.patchDraft(id, { blocked: [404,409,422].includes(code),
        message: code === 409 ? 'Submission conflicts with the saved attempt. It cannot overwrite a completed result.' :
          code === 422 ? 'Submission was rejected as invalid. The original payload is retained; inspect the safe attempt or contact support.' :
          code === 404 ? 'This attempt is unavailable or not owned by this account.' : 'Submission delivery is uncertain. Your original payload is retained and answer editing is locked.' });
      // Recovery is a read, never an automatic repetition of the write.
      if (![404,422].includes(code)) await this.check(id, true, code === 409);
    } finally { this.set({ busy: false }); }
  }
  async check(id: number, duringSend = false, conflict = false) {
    if (!this.current() || (!duringSend && this.state.busy)) return;
    if (!duringSend) this.set({ busy: true });
    try { this.saved(id, await this.session.result(id), conflict ? 'A completed result already existed. Its saved answers are shown; your conflicting payload did not overwrite it.' : 'Recovered the saved result. No submission was repeated.'); }
    catch (error) {
      if (!this.current()) return;
      const prefix = this.state.drafts[id]?.message || '';
      if (error instanceof ApiError && error.status === 404) {
        this.patchDraft(id, { blocked: true, message: 'This attempt is unavailable or not owned by this account. Your payload has not been repeated.' });
        return;
      }
      this.patchDraft(id, { message: prefix + (error instanceof ApiError && error.status === 409
        ? ' No complete result is available yet. Retry is identical only; historical incomplete records may require support.'
        : ' The saved result could not be checked. Try Check saved result when the service is available.') });
    } finally { if (!duringSend) this.set({ busy: false }); }
  }
}
const Context = createContext<AssessmentWorkspace | null>(null);
export function AssessmentProvider({ session, studentId, children }: { session: StudentSession; studentId: number; children: ReactNode }) {
  const [workspace] = useState(() => new AssessmentWorkspace(session, studentId));
  useEffect(() => {
    const generation = session.getSnapshot().generation;
    const unsubscribe = session.subscribe(() => {
      if (session.getSnapshot().generation !== generation) workspace.clear();
    });
    return () => { unsubscribe(); };
  }, [session, workspace]);
  return <Context.Provider value={workspace}>{children}</Context.Provider>;
}
export function useAssessments() {
  const workspace = useContext(Context); if (!workspace) throw new Error('Missing assessment scope');
  const state = useSyncExternalStore(workspace.subscribe, workspace.getSnapshot);
  return { workspace, state };
}
