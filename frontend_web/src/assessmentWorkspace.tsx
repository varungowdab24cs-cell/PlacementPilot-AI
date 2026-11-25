import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from 'react';
import { ApiError, StudentSession } from './api';
import { retainSubmission, type AssessmentResult, type StartedAttempt, type Submission } from './assessmentContracts';

export interface AttemptDraft {
  studentId: number; attempt: StartedAttempt; answers: Record<number, string>; position: number;
  pending: Submission | null; blocked: boolean; message: string; result?: AssessmentResult;
}
interface WorkspaceState {
  drafts: Record<number, AttemptDraft>; active: number | null; view: 'setup' | 'attempt' | 'result';
  result: AssessmentResult | null; busy: boolean; message: string; completionRevision: number;
  launch: { phase: 'idle' | 'creating' | 'starting' | 'uncertain'; assessmentId?: number; message?: string };
}
const initial = (): WorkspaceState => ({ drafts: {}, active: null, view: 'setup', result: null,
  busy: false, message: '', completionRevision: 0, launch: { phase: 'idle' } });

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
    this.set({ active: id, view: draft.result ? 'result' : 'attempt', result: draft.result || null, message: '' });
  }
  private remember(attempt: StartedAttempt) {
    if (this.state.drafts[attempt.attempt_id]) { this.select(attempt.attempt_id); return; }
    this.set({ drafts: { ...this.state.drafts, [attempt.attempt_id]: { studentId: this.studentId,
      attempt, answers: {}, position: 0, pending: null, blocked: false, message: '' } },
      active: attempt.attempt_id, view: 'attempt', result: null });
  }
  async start(subjectId: number, title: string, questionIds: number[]) {
    if (!this.current() || this.state.busy || this.state.launch.phase !== 'idle' || !questionIds.length) return;
    const ids = [...questionIds];
    this.set({ busy: true, message: '', launch: { phase: 'creating' } });
    let definitionId: number | undefined;
    try {
      const definition = await this.session.createAssessment({ subject_id: subjectId, title, question_ids: ids });
      if (!this.current()) return;
      definitionId = definition.id;
      this.set({ launch: { phase: 'starting', assessmentId: definitionId } });
      const started = await this.session.startAssessment(definitionId);
      if (!this.current()) return;
      if (started.assessment_id !== definitionId || started.questions.length !== ids.length || started.questions.some(q => !ids.includes(q.id))) throw new ApiError(502, 'The started attempt did not match the requested question set.');
      this.remember(started); this.set({ launch: { phase: 'idle' } });
    } catch (error) {
      if (!this.current()) return;
      this.set({ launch: { phase: 'uncertain', assessmentId: definitionId,
        message: `${definitionId ? `Assessment definition ${definitionId} was created. Starting` : 'Creating'} could not be confirmed. A write may already have succeeded. No automatic retry was made. Use a known attempt ID to resume; unfinished benchmark discovery is not available.` },
        message: error instanceof ApiError ? error.message : 'The operation was interrupted; its delivery is uncertain.' });
    } finally { this.set({ busy: false }); }
  }
  async resume(id: number) {
    if (!this.current() || this.state.busy || !Number.isSafeInteger(id) || id < 1) return;
    if (this.state.drafts[id]) { this.select(id); return; }
    this.set({ busy: true, message: '' });
    try {
      const attempt = await this.session.attempt(id);
      if (!this.current()) return;
      if (attempt.attempt_id !== id) throw new ApiError(502, 'The safe response did not match the requested attempt.');
      if (attempt.status === 'completed') {
        const result = await this.session.result(id); this.saved(id, result);
      } else {
        if (attempt.learning_path_item_id !== null) throw new ApiError(409,
          'This is learning-path practice. Resume it in the existing preparation app; this screen currently supports benchmark assessments.');
        this.remember(attempt);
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
  async review(id: number) {
    if (!this.current() || this.state.busy || !Number.isSafeInteger(id) || id < 1) return;
    this.set({ busy: true, message: '', view: 'setup', result: null });
    try { this.saved(id, await this.session.result(id)); }
    catch (error) { this.set({ message: error instanceof ApiError ? error.message : 'The saved result could not be retrieved.' }); }
    finally { this.set({ busy: false }); }
  }
  async submit(id: number) {
    const draft = this.state.drafts[id];
    if (!this.current() || !draft || this.state.busy || draft.pending || draft.result) return;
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
