import { afterEach, describe, expect, it, vi } from 'vitest';
import { StudentSession, ApiError, safeDestination } from '../api';
import { student, json } from './fixtures';

let session: StudentSession;
afterEach(() => session?.logout());
describe('session boundary and transport', () => {
  it('allowlists only supported internal destinations', () => {
    expect(safeDestination('/profile')).toBe('/profile');
    for (const value of ['https://evil.test', '//evil.test', '/profile?redirect=evil', '/assessment', null]) expect(safeDestination(value)).toBe('/dashboard');
  });
  it('keeps tokens in memory and omits browser credentials', async () => {
    session = new StudentSession(); session.authenticate('synthetic-token', 3600);
    const fetcher = vi.spyOn(globalThis, 'fetch').mockResolvedValue(json(student));
    const local = vi.spyOn(Storage.prototype, 'setItem');
    await session.profile(new AbortController().signal);
    expect(fetcher.mock.calls[0][1]).toMatchObject({ credentials: 'omit', cache: 'no-store', headers: { Authorization: 'Bearer synthetic-token' } });
    expect(local).not.toHaveBeenCalled(); expect(document.cookie).toBe('');
  });
  it('rejects a late student A response after logout and student B login', async () => {
    session = new StudentSession(); session.authenticate('student-a', 3600);
    let resolve!: (r: Response) => void;
    const fetcher = vi.spyOn(globalThis, 'fetch').mockImplementationOnce(() => new Promise(r => { resolve = r; }));
    const pending = session.profile(new AbortController().signal).catch(error => error);
    const signal = fetcher.mock.calls[0][1]?.signal;
    session.logout(); session.authenticate('student-b', 3600);
    expect(signal?.aborted).toBe(true);
    resolve(json(student, 401));
    expect((await pending).name).toBe('AbortError');
    expect(session.getSnapshot().authenticated).toBe(true);
    fetcher.mockResolvedValueOnce(json({ ...student, id: 2, full_name: 'Student B' }));
    expect((await session.profile(new AbortController().signal)).full_name).toBe('Student B');
  });
  it('expires the session on a protected 401 but not invalid login', async () => {
    session = new StudentSession(); const fetcher = vi.spyOn(globalThis, 'fetch');
    fetcher.mockResolvedValueOnce(json({ detail: 'Invalid' }, 401));
    await expect(session.login('a@example.com', 'invalid', new AbortController().signal)).rejects.toMatchObject({ message: 'Email or password is incorrect.' });
    session.authenticate('synthetic', 3600);
    fetcher.mockResolvedValueOnce(json({}, 401));
    await expect(session.profile(new AbortController().signal)).rejects.toMatchObject({ name: 'AbortError' });
    expect(session.getSnapshot()).toMatchObject({ authenticated: false, notice: expect.stringContaining('expired') });
  });
  it('bounds requests, never retries writes, and sanitizes server exceptions', async () => {
    session = new StudentSession(); session.authenticate('synthetic', 3600);
    const fetcher = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(json({ detail: 'PRIVATE PROVIDER SECRET' }, 500));
    await expect(session.updateProfile(student, new AbortController().signal)).rejects.toMatchObject({ message: 'The service is temporarily unavailable. Please try again later.' });
    expect(fetcher).toHaveBeenCalledTimes(1);
    vi.useFakeTimers();
    fetcher.mockImplementationOnce((_url, options) => new Promise((_resolve, reject) => options?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))));
    const pending = session.profile(new AbortController().signal).catch(error => error);
    await vi.advanceTimersByTimeAsync(15000);
    expect(await pending).toBeInstanceOf(ApiError);
    expect((await pending).message).toContain('timed out');
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it('cancels a page request and rejects malformed metric responses', async () => {
    session = new StudentSession(); session.authenticate('synthetic', 3600);
    const fetcher = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(json({ overall_score: 999 }));
    await expect(session.mastery(new AbortController().signal)).rejects.toMatchObject({ status: 502 });
    const controller = new AbortController(); controller.abort();
    await expect(session.profile(controller.signal)).rejects.toMatchObject({ name: 'AbortError' });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it('clears authentication at the server-provided expiry', async () => {
    vi.useFakeTimers(); session = new StudentSession(); session.authenticate('synthetic', 1);
    await vi.advanceTimersByTimeAsync(1000);
    expect(session.getSnapshot().authenticated).toBe(false);
  });
});
