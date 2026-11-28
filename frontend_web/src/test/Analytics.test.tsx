import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { App } from '../App';
import { StudentSession, safeDestination } from '../api';
import { analyticsMastery, studentAnalytics } from '../analyticsContracts';
import { emptyMetrics, evidenceMetrics, student, json } from './fixtures';

const empty = { pre_test_score: null, post_test_score: null, assessment_history: [], topic_mastery_history: [] };
const research = { ...empty, pre_test_score: 0, post_test_score: 75,
  assessment_history: [{ attempt_id: 8, assessment_id: 2, assessment_title: 'Loops benchmark', phase: null, score: 75, answered_questions: 3, total_questions: 4, completion_rate: 75, completed_at: '2026-11-27T08:00:00Z' }],
  topic_mastery_history: [{ topic_id: 3, topic_name: 'Loops', score: 81.25, is_sufficient: true, assessment_count: 2, recorded_at: '2026-11-27T08:00:00Z' }] };
let session: StudentSession;
afterEach(() => session?.logout());
function mount(options = { populated: false, fail: false }, authenticated = true) {
  const fetcher = vi.spyOn(globalThis, 'fetch').mockImplementation(async input => {
    const path = String(input);
    if (path === '/api/students/me') return json(student);
    if (options.fail) return json({ detail: 'private internals' }, 503);
    if (path === '/api/adaptive/mastery') return json(options.populated ? { ...evidenceMetrics, topics: evidenceMetrics.topics.map(t => ({ ...t, accuracy: 75, consistency: 100, practice_completion: null })) } : emptyMetrics);
    if (path === '/api/research/student-analytics') return json(options.populated ? research : empty);
    if (path === '/api/dsa/practice/stats') return json({ attempted: 1, solved: 1, need_help: 0, skipped: 0, self_reported_count: 1, verified_count: 0, average_solving_time_seconds: null });
    throw new Error('Unexpected request');
  });
  session = new StudentSession(); if (authenticated) session.authenticate('synthetic', 3600);
  render(<MemoryRouter initialEntries={['/analytics']}><App session={session} /></MemoryRouter>);
  return fetcher;
}
it('protects analytics and allowlists its sign-in destination', async () => {
  const fetcher = mount(undefined, false);
  expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
  expect(fetcher).not.toHaveBeenCalled(); expect(safeDestination('/analytics')).toBe('/analytics');
  expect(safeDestination('/analytics?returnTo=https://evil.test')).toBe('/dashboard');
});
it('renders real metric meanings, saved denominators and result links without writes', async () => {
  const fetcher = mount({ populated: true, fail: false });
  expect(await screen.findByText('6 correct / 8 assessed questions')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Loops benchmark' })).toHaveAttribute('href', '/assessments?result=8');
  expect(screen.getByText('3 / 4')).toBeInTheDocument(); expect(screen.getByText('0%')).toBeInTheDocument();
  expect(screen.getByText('1 self-reported records / 0 verified records')).toBeInTheDocument();
  expect(screen.getAllByText('81.3%')).toHaveLength(3);
  expect(fetcher.mock.calls.every(([, init]) => (!init?.method || init.method === 'GET'))).toBe(true);
});
it('keeps unavailable evidence separate from zero and provides empty history guidance', async () => {
  mount(); expect(await screen.findByText('No topic evidence is available yet.')).toBeInTheDocument();
  expect(screen.getAllByText('Unavailable')).toHaveLength(4);
  expect(screen.queryByText('0%')).not.toBeInTheDocument();
  expect(screen.getByText('No sufficient mastery snapshots are available yet.')).toBeInTheDocument();
});
it('sanitizes failures and refreshes with reads only', async () => {
  const options = { populated: false, fail: true }; const fetcher = mount(options);
  expect(await screen.findByRole('alert')).toHaveTextContent('temporarily unavailable');
  expect(screen.queryByText('private internals')).not.toBeInTheDocument();
  options.fail = false; await userEvent.click(screen.getByRole('button', { name: 'Refresh analytics' }));
  expect(await screen.findByText('No topic evidence is available yet.')).toBeInTheDocument();
  expect(fetcher.mock.calls.every(([, init]) => (!init?.method || init.method === 'GET'))).toBe(true);
});
it('clears analytics when its backend rejects an expired session', async () => {
  const fetcher = mount();
  await screen.findByText('No topic evidence is available yet.');
  fetcher.mockResolvedValue(json({}, 401));
  await userEvent.click(screen.getByRole('button', { name: 'Refresh analytics' }));
  await waitFor(() => expect(session.getSnapshot().authenticated).toBe(false));
  expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
  expect(screen.queryByRole('heading', { name: 'My analytics' })).not.toBeInTheDocument();
});
it('rejects malformed analytics instead of rendering fabricated evidence', () => {
  expect(() => studentAnalytics({ ...empty, pre_test_score: 101 })).toThrow();
  expect(() => studentAnalytics({ ...research, assessment_history: [{ ...research.assessment_history[0], total_questions: 2 }] })).toThrow();
  expect(() => studentAnalytics({ ...empty, topic_mastery_history: [{}] })).toThrow();
  expect(() => analyticsMastery(evidenceMetrics)).toThrow();
});
