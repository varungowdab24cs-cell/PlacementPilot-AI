import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, StudentSession, safeDestination } from '../api';
import { AssessmentWorkspace } from '../assessmentWorkspace';
import { assessmentResult, ownedAttempt, retainSubmission, safeQuestions } from '../assessmentContracts';
import { attempt, questions, result } from './assessmentFixtures';

let session: StudentSession;
afterEach(() => session?.logout());
function setup() {
  session = new StudentSession(); session.authenticate('synthetic', 3600);
  return new AssessmentWorkspace(session, 1);
}
describe('assessment workspace', () => {
  it('projects safe questions, rejects malformed content, and allowlists numeric route parameters', () => {
    expect(safeQuestions([{ ...questions[0], correct_answer: 'secret', explanation: 'secret' }])[0]).not.toHaveProperty('correct_answer');
    expect(() => safeQuestions([{ ...questions[0], options: [] }])).toThrow();
    expect(() => ownedAttempt({ ...attempt, questions: [] })).toThrow();
    expect(() => assessmentResult({ ...result, answers: [] })).toThrow();
    expect(safeDestination('/assessments?attempt=8')).toBe('/assessments?attempt=8');
    expect(safeDestination('/assessments?result=8')).toBe('/assessments?result=8');
    expect(safeDestination('/assessments?attempt=8&redirect=https://evil.test')).toBe('/dashboard');
  });
  it('normalizes ordering, omits unanswered/timing, and freezes every payload level', () => {
    const payload = retainSubmission({ 22: 'B', 11: '0 then 1' });
    expect(payload).toEqual({ answers: [{ question_id: 11, selected_answer: '0 then 1' }, { question_id: 22, selected_answer: 'B' }] });
    expect(Object.isFrozen(payload) && Object.isFrozen(payload.answers) && Object.isFrozen(payload.answers[0])).toBe(true);
    expect(JSON.stringify(payload)).not.toContain('time');
  });
  it('starts once under concurrent clicks and retains separate drafts', async () => {
    const workspace = setup();
    let resolve!: (value: { id: number; question_count: number }) => void;
    const create = vi.spyOn(session,'createAssessment').mockImplementationOnce(() => new Promise(r => { resolve = r; }));
    const start = vi.spyOn(session,'startAssessment').mockResolvedValueOnce(attempt);
    const pending = workspace.start(1,'Benchmark',[11,22]);
    await workspace.start(1,'Benchmark',[11,22]);
    expect(create).toHaveBeenCalledTimes(1);
    resolve({ id:3, question_count:2 }); await pending;
    workspace.answer(8,11,'0 then 1'); workspace.position(8,1); workspace.setup();
    create.mockResolvedValueOnce({ id:4, question_count:2 }); start.mockResolvedValueOnce({ ...attempt, attempt_id:9, assessment_id:4 });
    await workspace.start(1,'Another',[11,22]);
    expect(workspace.getSnapshot().drafts[9].answers).toEqual({});
    workspace.select(8);
    expect(workspace.getSnapshot().drafts[8]).toMatchObject({ answers:{11:'0 then 1'}, position:1, studentId:1 });
    expect(start).toHaveBeenCalledTimes(2);
  });
  it('does not blindly repeat uncertain create/start delivery', async () => {
    const workspace = setup();
    const create = vi.spyOn(session,'createAssessment').mockResolvedValue({ id:3,question_count:2 });
    const start = vi.spyOn(session,'startAssessment').mockRejectedValue(new ApiError(0,'Timeout'));
    await workspace.start(1,'Benchmark',[11,22]); await workspace.start(1,'Benchmark',[11,22]);
    expect(workspace.getSnapshot().launch).toMatchObject({ phase:'uncertain',assessmentId:3 });
    expect(create).toHaveBeenCalledTimes(1); expect(start).toHaveBeenCalledTimes(1);
  });
  it('retrieves the same owned attempt after session loss without writes', async () => {
    const workspace = setup(); const safe = vi.spyOn(session,'attempt').mockResolvedValue(attempt);
    const start = vi.spyOn(session,'startAssessment'); await workspace.resume(8);
    expect(workspace.getSnapshot().drafts[8].answers).toEqual({});
    expect(workspace.getSnapshot().drafts[8].message).toContain('not retained');
    await workspace.resume(8); expect(safe).toHaveBeenCalledTimes(1); expect(start).not.toHaveBeenCalled();
  });
  it('resumes path practice and enforces its all-answer completion rule', async () => {
    const workspace=setup(); vi.spyOn(session,'attempt').mockResolvedValue({...attempt,learning_path_item_id:19});
    const submit=vi.spyOn(session,'submitAssessment'); await workspace.resume(8);
    expect(workspace.getSnapshot().drafts[8].practiceItemId).toBe(19);
    await workspace.submit(8);
    expect(workspace.getSnapshot().drafts[8].message).toContain('Answer every practice question');
    expect(submit).not.toHaveBeenCalled();
  });
  it('locks an immutable payload, retries identically, and blocks duplicate submissions', async () => {
    const workspace = setup(); vi.spyOn(session,'attempt').mockResolvedValue(attempt); await workspace.resume(8);
    workspace.answer(8,11,'0 then 1');
    const submit = vi.spyOn(session,'submitAssessment').mockRejectedValueOnce(new ApiError(0,'lost response')).mockResolvedValueOnce(result);
    vi.spyOn(session,'result').mockRejectedValue(new ApiError(409,'incomplete'));
    await workspace.submit(8); const retained = workspace.getSnapshot().drafts[8].pending;
    workspace.answer(8,11,'1 then 2'); workspace.answer(8,22,'B');
    expect(workspace.getSnapshot().drafts[8].pending).toBe(retained);
    await Promise.all([workspace.retry(8),workspace.retry(8)]);
    expect(submit).toHaveBeenCalledTimes(2); expect(submit.mock.calls[1][1]).toBe(submit.mock.calls[0][1]);
    expect(workspace.getSnapshot().result?.score).toBe(50);
  });
  it('recovers a committed lost response via GET without repeating the write', async () => {
    const workspace = setup(); vi.spyOn(session,'attempt').mockResolvedValue(attempt); await workspace.resume(8);
    const submit = vi.spyOn(session,'submitAssessment').mockRejectedValue(new ApiError(503,'lost response'));
    const get = vi.spyOn(session,'result').mockResolvedValue(result);
    await workspace.submit(8);
    expect(workspace.getSnapshot().result).toEqual(result); expect(workspace.getSnapshot().completionRevision).toBe(1);
    expect(get).toHaveBeenCalledOnce(); expect(submit).toHaveBeenCalledOnce();
  });
  it('checks a saved result after an interrupted send rather than assuming failure', async () => {
    const workspace = setup(); vi.spyOn(session,'attempt').mockResolvedValue(attempt); await workspace.resume(8);
    const submit = vi.spyOn(session,'submitAssessment').mockRejectedValue(new DOMException('Cancelled','AbortError'));
    const get = vi.spyOn(session,'result').mockResolvedValue(result);
    await workspace.submit(8);
    expect(workspace.getSnapshot().result?.attempt_id).toBe(8);
    expect(submit).toHaveBeenCalledTimes(1); expect(get).toHaveBeenCalledTimes(1);
  });
  it.each([404,409,422])('handles definitive %i without overwriting or repeating work', async code => {
    const workspace = setup(); vi.spyOn(session,'attempt').mockResolvedValue(attempt); await workspace.resume(8);
    const submit = vi.spyOn(session,'submitAssessment').mockRejectedValue(new ApiError(code,'Rejected'));
    vi.spyOn(session,'result').mockRejectedValue(new ApiError(409,'Incomplete'));
    await workspace.submit(8); await workspace.retry(8);
    expect(workspace.getSnapshot().drafts[8].blocked).toBe(true);
    expect(workspace.getSnapshot().drafts[8].pending).toEqual({ answers:[] });
    expect(submit).toHaveBeenCalledTimes(1);
  });
  it('recovers the existing result after a conflicting submission without overwriting it', async () => {
    const workspace=setup(); vi.spyOn(session,'attempt').mockResolvedValue(attempt); await workspace.resume(8);
    const submit=vi.spyOn(session,'submitAssessment').mockRejectedValue(new ApiError(409,'Conflict'));
    vi.spyOn(session,'result').mockResolvedValue(result);
    await workspace.submit(8);
    expect(workspace.getSnapshot().result).toEqual(result);
    expect(workspace.getSnapshot().message).toContain('did not overwrite');
    expect(submit).toHaveBeenCalledTimes(1);
  });
  it('opens existing completed results and checks identifiers', async () => {
    const workspace = setup(); vi.spyOn(session,'attempt').mockResolvedValue({ ...attempt,status:'completed',completed_at:result.completed_at,result_attempt_id:8 });
    const get = vi.spyOn(session,'result').mockResolvedValue(result); await workspace.resume(8);
    expect(workspace.getSnapshot().view).toBe('result'); expect(get).toHaveBeenCalledTimes(1);
    get.mockResolvedValueOnce({ ...result,attempt_id:99 }); await workspace.review(8);
    expect(workspace.getSnapshot().message).toContain('identifiers');
  });
  it('ignores a late owned response after the student generation changes', async () => {
    const workspace = setup(); let resolve!: (value: typeof attempt) => void;
    vi.spyOn(session,'attempt').mockImplementationOnce(() => new Promise(r => { resolve = r; }));
    const pending = workspace.resume(8); session.logout(); session.authenticate('other-student',3600);
    resolve(attempt); await pending; expect(workspace.getSnapshot().drafts).toEqual({});
  });
});
