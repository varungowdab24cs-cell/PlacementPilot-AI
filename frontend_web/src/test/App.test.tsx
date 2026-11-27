import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { App } from '../App';
import { StudentSession } from '../api';
import { student, json, emptyMetrics, evidenceMetrics } from './fixtures';

const sessions: StudentSession[] = [];
afterEach(() => { for (const session of sessions) session.logout(); sessions.length = 0; });
function Location() { const location = useLocation(); return <output aria-label="Current route">{location.pathname + location.search}</output>; }
function mount(route = '/dashboard', signedIn = false) {
  const session = new StudentSession(); sessions.push(session);
  if (signedIn) session.authenticate('synthetic', 3600);
  render(<MemoryRouter initialEntries={[route]}><App session={session} /><Location /></MemoryRouter>);
  return session;
}
function backend(options: { evidence?: boolean; loginInvalid?: boolean; dashboardError?: boolean; saveStatus?: number } = {}) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const path = String(input); const method = init?.method || 'GET';
    if (path === '/api/auth/login') return options.loginInvalid ? json({}, 401) : json({ access_token: 'test', token_type: 'bearer', expires_in: 3600 });
    if (path === '/api/auth/register') return json(student, 201);
    if (path === '/api/students/me') {
      if (method === 'PATCH') {
        if (options.saveStatus === 422) return json({ detail: [{ loc: ['body', 'target_company_categories'], type: 'value_error', msg: 'private', input: 'private' }] }, 422);
        if (options.saveStatus === 500) return json({ detail: 'Private stack trace' }, 500);
        return json({ ...student, ...JSON.parse(init?.body as string) });
      }
      return json(student);
    }
    if (path === '/api/adaptive/mastery') return options.dashboardError ? json({}, 503) : json(options.evidence ? evidenceMetrics : emptyMetrics);
    if (path === '/api/assessments/history') return json(options.evidence ? [{ attempt_id: 8, assessment_id: 2, assessment_title: 'Loops benchmark', score: 75, answered_questions: 3, completed_at: '2026-11-25T08:00:00Z' }] : []);
    if (path === '/api/adaptive/recommendations') return json([]);
    throw new Error(`Unexpected test request ${path}`);
  });
}
async function signIn() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText('Email', { exact: true }), 'student@example.com');
  await user.type(screen.getByLabelText('Password', { exact: true }), 'synthetic-password');
  await user.click(screen.getByRole('button', { name: 'Sign in' }));
}

it('distinguishes empty recommended focus with sufficient topic evidence from first use', async () => {
  backend({evidence:true}); mount('/dashboard',true);
  expect(await screen.findByRole('heading',{name:'No current recommended focus'})).toBeVisible();
  expect(screen.queryByRole('heading',{name:'A plan needs evidence'})).not.toBeInTheDocument();
  expect(screen.getByText(/does not establish proficiency across all topics/)).toBeVisible();
});

it('keeps insufficient topic evidence distinct from no current focus', async () => {
  const fetcher=backend(); const fallback=fetcher.getMockImplementation()!;
  fetcher.mockImplementation(async(input,init)=>String(input)==='/api/adaptive/mastery' ?
    json({...emptyMetrics,completed_attempts:1,assessed_topics:1,observed_accuracy:100,correct_answers:4,assessed_questions:4}):fallback(input,init));
  mount('/dashboard',true);
  expect(await screen.findByRole('heading',{name:'More topic evidence is needed'})).toBeVisible();
  expect(screen.queryByRole('heading',{name:'No current recommended focus'})).not.toBeInTheDocument();
});

it('resolves a protected profile URL without fetching data, retaining destination on invalid login', async () => {
  const options = { loginInvalid: true }; const fetcher = backend(options); mount('/profile');
  expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
  expect(fetcher).not.toHaveBeenCalled();
  expect(screen.getByLabelText('Current route')).toHaveTextContent('/sign-in?returnTo=%2Fprofile');
  await signIn();
  expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.');
  expect(screen.getByLabelText('Current route')).toHaveTextContent('returnTo=%2Fprofile');
  options.loginInvalid = false;
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
  expect(await screen.findByRole('heading', { name: 'Your profile' })).toBeInTheDocument();
});

it('rejects an external return destination and uses the real dashboard contract', async () => {
  backend(); mount('/sign-in?returnTo=https://evil.test'); await signIn();
  expect(await screen.findByRole('heading', { name: 'Your preparation, at a glance' })).toBeInTheDocument();
  expect(screen.getByLabelText('Current route')).toHaveTextContent('/dashboard');
});

it('registers once and offers sign-in with the intended destination', async () => {
  const fetcher = backend(); mount('/register?returnTo=%2Fprofile');
  await userEvent.type(screen.getByLabelText('Full name'), 'Synthetic Student');
  await userEvent.type(screen.getByLabelText('Email', { exact: true }), 'student@example.com');
  await userEvent.type(screen.getByLabelText('Password', { exact: true }), 'synthetic-password');
  await userEvent.click(screen.getByRole('button', { name: 'Create account' }));
  expect(await screen.findByText('Account created. Sign in with your new credentials.')).toBeInTheDocument();
  expect(screen.getByLabelText('Current route')).toHaveTextContent('returnTo=%2Fprofile');
  expect(fetcher).toHaveBeenCalledTimes(1);
  expect(JSON.parse(fetcher.mock.calls[0][1]?.body as string)).toEqual({ full_name: 'Synthetic Student', email: 'student@example.com', password: 'synthetic-password' });
});

it('shows exact persisted accuracy, estimated mastery scope, completion and recent results', async () => {
  backend({ evidence: true }); mount('/dashboard', true);
  expect(await screen.findByText('6 correct / 8 assessed questions')).toBeInTheDocument();
  expect(screen.getAllByText('75%').length).toBe(2);
  expect(screen.getAllByText('81.3%').length).toBe(2);
  expect(screen.getByText('1 assessed / 6 available MCQ topics')).toBeInTheDocument();
  expect(screen.getByText('Completion does not establish correctness or mastery')).toBeInTheDocument();
  expect(screen.getByText('Loops benchmark')).toBeInTheDocument();
  await userEvent.click(screen.getByText('How to read these metrics'));
  expect(screen.getByText(/MCQ path practice is counted once/)).toBeInTheDocument();
});

it('keeps unavailable mastery distinct from zero and renders honest empty states', async () => {
  backend(); mount('/dashboard', true);
  expect(await screen.findByText('Your first result starts the story')).toBeInTheDocument();
  expect(screen.getAllByText('Unavailable')).toHaveLength(2);
  expect(screen.queryByText('0%')).not.toBeInTheDocument();
  expect(screen.getByText('A plan needs evidence')).toBeInTheDocument();
  expect(screen.getByText('0 correct / 0 assessed questions')).toBeInTheDocument();
});

it('reports dashboard failures without fake metrics and allows a read refresh', async () => {
  const options = { dashboardError: true }; backend(options); mount('/dashboard', true);
  expect(await screen.findByRole('alert')).toHaveTextContent('temporarily unavailable');
  expect(screen.queryByText('Observed accuracy')).not.toBeInTheDocument();
  options.dashboardError = false; await userEvent.click(screen.getByRole('button', { name: 'Refresh overview' }));
  expect(await screen.findByText('Observed accuracy')).toBeInTheDocument();
});

it('saves only supported profile fields and updates the shared account name', async () => {
  const fetcher = backend(); mount('/profile', true);
  const name = await screen.findByLabelText('Full name'); await userEvent.clear(name); await userEvent.type(name, 'Updated Student');
  await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));
  expect(await screen.findByText('Your profile has been saved.')).toBeInTheDocument();
  const [, init] = fetcher.mock.calls.find(([, value]) => value?.method === 'PATCH')!;
  expect(JSON.parse(init?.body as string)).toEqual({ full_name: 'Updated Student', department: 'CSE', semester: 5,
    programming_language_preference: 'Python', target_company_categories: ['product'], preparation_goals: 'Practice arrays' });
  expect(screen.queryByLabelText('Email')).not.toBeInTheDocument();
  expect(screen.getByText('Updated Student', { selector: '.account-panel p' })).toBeInTheDocument();
});

it('keeps profile drafts and displays backend field errors without retrying the write', async () => {
  const fetcher = backend({ saveStatus: 422 }); mount('/profile', true);
  const goals = await screen.findByLabelText('Preparation goals'); fireEvent.change(goals, { target: { value: 'Retain this draft' } });
  await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Your edits are kept');
  expect(screen.getByLabelText('Target company categories')).toHaveAttribute('aria-invalid', 'true');
  expect(goals).toHaveValue('Retain this draft');
  expect(fetcher.mock.calls.filter(([, value]) => value?.method === 'PATCH')).toHaveLength(1);
});

it('clears protected data on expiry and returns to the intended profile route', async () => {
  backend(); const session = mount('/profile', true);
  await screen.findByLabelText('Full name'); act(() => session.expire());
  expect(await screen.findByText('Your session expired. Sign in again to continue.')).toBeInTheDocument();
  expect(screen.queryByDisplayValue(student.full_name)).not.toBeInTheDocument();
  await signIn(); expect(await screen.findByRole('heading', { name: 'Your profile' })).toBeInTheDocument();
});

it('logout clears the old destination and drafts before another student signs in', async () => {
  const fetcher = backend(); mount('/profile', true);
  const goals = await screen.findByLabelText('Preparation goals'); fireEvent.change(goals, { target: { value: 'Private student A draft' } });
  fireEvent.click(screen.getByText('Account', { selector: '.account-label' }));
  await userEvent.click(screen.getByRole('button', { name: 'Log out' }));
  expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
  expect(screen.getByLabelText('Current route')).toHaveTextContent('/sign-in');
  expect(screen.getByLabelText('Current route').textContent).not.toContain('returnTo');
  fetcher.mockImplementation(async input => {
    if (String(input) === '/api/auth/login') return json({ access_token:'student-b',token_type:'bearer',expires_in:3600 });
    if (String(input) === '/api/students/me') return json({ ...student, id:2, full_name:'Student B',preparation_goals:null });
    return json(String(input) === '/api/adaptive/mastery' ? emptyMetrics : []);
  });
  await signIn(); expect(await screen.findByText('Welcome back, Student B. Here’s the evidence so far.')).toBeInTheDocument();
  expect(screen.queryByDisplayValue('Private student A draft')).not.toBeInTheDocument();
});

it('distinguishes unknown routes', async () => {
  backend(); mount('/not-a-route'); expect(screen.getByRole('heading', { name:'Page not found' })).toBeInTheDocument();
});

it('opens and closes an accessible navigation drawer with focus return', async () => {
  backend(); mount('/dashboard', true);
  await screen.findByText('Your first result starts the story');
  const button = screen.getByRole('button', { name: 'Open navigation' });
  expect(screen.getByText('Account', { selector: '.account-label' }).closest('summary')).toHaveAccessibleName('Account');
  await userEvent.click(button);
  const dialog = screen.getByRole('dialog', { name: 'Navigation' });
  expect(dialog).toHaveAttribute('open');
  expect(within(dialog).getByRole('link', { name: /^Dashboard$/ })).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Close navigation' }));
  expect(dialog).not.toHaveAttribute('open');
  expect(button).toHaveFocus();
});
