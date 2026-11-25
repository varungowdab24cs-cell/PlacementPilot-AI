import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { ApiError, isCancelled, safeDestination } from '../api';
import { useSession } from '../auth';
import { Field, fieldA11y, Status } from '../components';

export function AuthPage({ register = false }: { register?: boolean }) {
  const { session, authenticated, notice } = useSession();
  const [query] = useSearchParams();
  const destination = safeDestination(query.get('returnTo'));
  const [fullName, setFullName] = useState(''); const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false); const [error, setError] = useState<ApiError | null>(null);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  const navigate = useNavigate();
  if (authenticated) return <Navigate to={destination} replace />;
  async function submit(event: FormEvent) {
    event.preventDefault(); if (busy) return;
    const controller = new AbortController(); request.current = controller;
    setBusy(true); setError(null);
    try {
      if (register) {
        await session.register({ full_name: fullName, email, password }, controller.signal);
        setPassword('');
        navigate(`/sign-in?returnTo=${encodeURIComponent(destination)}&registered=1`, { replace: true });
      } else {
        const result = await session.login(email, password, controller.signal);
        if (controller.signal.aborted) return;
        setPassword(''); session.authenticate(result.token, result.expiresIn);
        navigate(destination, { replace: true });
      }
    } catch (failure) {
      if (!isCancelled(failure)) setError(failure instanceof ApiError ? failure : new ApiError(0, 'Unable to complete the request.'));
    } finally { if (!controller.signal.aborted) setBusy(false); }
  }
  const fields = error?.fields || {};
  return <main className="auth-layout"><section className="auth-story" aria-label="About PlacementPilot">
    <Link to="/" className="brand"><span className="brand-mark" aria-hidden="true">P</span><span>PlacementPilot <em>AI</em></span></Link>
    <div><span className="eyebrow">A clearer view of your preparation</span><h1>Your next step,<br />backed by evidence.</h1>
      <p>Understand your results, keep your goals in view, and prepare with purpose.</p></div>
    <small>Observed results. Honest estimates. Your progress.</small>
  </section><section className="auth-form-panel"><div className="auth-form-inner">
    <span className="eyebrow">Student account</span><h2>{register ? 'Create your account' : 'Welcome back'}</h2>
    <p>{register ? 'Start with your name, email, and a password.' : 'Sign in to see your preparation overview.'}</p>
    {notice && <Status>{notice}</Status>}
    {query.get('registered') === '1' && <Status>Account created. Sign in with your new credentials.</Status>}
    <p className="session-note">For your privacy, signing in lasts only in this tab’s current session. A page reload may require sign-in again.</p>
    {error && <Status error>{error.message}</Status>}
    <form onSubmit={submit} aria-busy={busy}>
      {register && <Field name="full_name" label="Full name" error={fields.full_name}>
        <input id="full_name" autoComplete="name" value={fullName} onChange={e => setFullName(e.target.value)} required maxLength={150} disabled={busy} {...fieldA11y('full_name', fields)} />
      </Field>}
      <Field name="email" label="Email" error={fields.email}><input id="email" type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} required disabled={busy} {...fieldA11y('email', fields)} /></Field>
      <Field name="password" label="Password" hint={register ? '8–128 characters.' : undefined} error={fields.password}>
        <input id="password" type="password" autoComplete={register ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)} minLength={register ? 8 : 1} maxLength={128} required disabled={busy} {...fieldA11y('password', fields, register)} />
      </Field>
      <button className="button primary full" disabled={busy}>{busy ? (register ? 'Creating account…' : 'Signing in…') : (register ? 'Create account' : 'Sign in')}</button>
      {busy && <span role="status" className="visually-hidden">Request in progress</span>}
    </form>
    <p className="auth-switch">{register ? 'Already have an account? ' : 'New to PlacementPilot? '}
      <Link to={`${register ? '/sign-in' : '/register'}?returnTo=${encodeURIComponent(destination)}`}>{register ? 'Sign in' : 'Create account'}</Link></p>
    <small>Account and preparation data come from your PlacementPilot backend.</small>
  </div></section></main>;
}
