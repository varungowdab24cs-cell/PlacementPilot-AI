import { TutorProvider } from './tutorWorkspace';
import { CodingProvider } from './codingWorkspace';
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import type { Profile } from './contracts';
import { useSession } from './auth';
import { Status } from './components';
import { useResource } from './useResource';
import { AssessmentProvider } from './assessmentWorkspace';

const ProfileContext = createContext<{ student: Profile; update: (value: Profile) => void } | null>(null);
export function useProfile() {
  const value = useContext(ProfileContext);
  if (!value) throw new Error('Missing student profile');
  return value;
}
export function Brand() {
  return <Link className="brand" to="/dashboard" aria-label="PlacementPilot AI dashboard"><span className="brand-mark" aria-hidden="true">P</span><span>PlacementPilot <em>AI</em></span></Link>;
}
export function Shell() {
  const { session } = useSession();
  const [revision, setRevision] = useState(0);
  const load = useCallback((signal: AbortSignal) => session.profile(signal), [session]);
  const state = useResource(load, revision);
  const [student, setStudent] = useState<Profile | null>(null);
  useEffect(() => { if (state.data) setStudent(state.data); }, [state.data]);
  const dialog = useRef<HTMLDialogElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const account = useRef<HTMLDetailsElement>(null);
  const location = useLocation(); const navigate = useNavigate();
  useEffect(() => {
    if (account.current) account.current.open = false;
    if (dialog.current?.open) dialog.current.close();
  }, [location.pathname]);
  const logout = () => { session.logout(); navigate('/sign-in', { replace: true }); };
  return <div className="app-shell"><a className="skip-link" href="#main">Skip to content</a>
    <header className="topbar"><Brand /><nav className="desktop-nav" aria-label="Main navigation"><NavLink to="/dashboard">Dashboard</NavLink><NavLink to="/assessments">Assessments</NavLink><NavLink to="/learning-path">Learning path</NavLink><NavLink to="/coding-practice">Coding practice</NavLink><NavLink to="/ai-tutor">AI tutor</NavLink><NavLink to="/analytics">Analytics</NavLink></nav>
      <div className="account-controls"><button ref={menuButton} className="icon-button mobile-menu" aria-label="Open navigation" aria-haspopup="dialog" onClick={() => dialog.current?.showModal()}>☰</button>
        <details className="account-menu" ref={account} onKeyDown={event => {
          if (event.key === 'Escape' && account.current) { account.current.open = false; account.current.querySelector('summary')?.focus(); }
        }}><summary aria-label="Account"><span className="avatar" aria-hidden="true">{student?.full_name.slice(0,1).toUpperCase() || 'P'}</span><span className="account-label">Account</span><span aria-hidden="true">⌄</span></summary>
          <div className="account-panel"><p>{student?.full_name || 'Student account'}</p><Link to="/profile">Profile</Link><button onClick={logout}>Log out</button></div>
        </details></div>
    </header>
    <dialog ref={dialog} className="navigation-drawer" aria-label="Navigation" onClose={() => menuButton.current?.focus()} onClick={event => { if (event.target === event.currentTarget) dialog.current?.close(); }}>
      <div className="drawer-heading"><Brand /><button className="icon-button" aria-label="Close navigation" onClick={() => dialog.current?.close()}>×</button></div>
      <nav aria-label="Mobile navigation"><NavLink to="/dashboard" onClick={() => dialog.current?.close()}>Dashboard</NavLink><NavLink to="/assessments" onClick={() => dialog.current?.close()}>Assessments</NavLink><NavLink to="/learning-path" onClick={() => dialog.current?.close()}>Learning path</NavLink><NavLink to="/coding-practice" onClick={() => dialog.current?.close()}>Coding practice</NavLink><NavLink to="/ai-tutor" onClick={() => dialog.current?.close()}>AI tutor</NavLink><NavLink to="/analytics" onClick={() => dialog.current?.close()}>Analytics</NavLink></nav>
      <p className="muted">Profile and Log out are in your account menu.</p>
    </dialog>
    <main id="main" className="main-content">
      {state.loading && !student && <Status>Loading your student account…</Status>}
      {state.error && <Status error>{state.error} <button className="text-button" onClick={() => setRevision(v => v + 1)}>Retry account load</button></Status>}
      {student && <ProfileContext.Provider value={{ student, update: setStudent }}><AssessmentProvider key={student.id} studentId={student.id} session={session}><CodingProvider key={student.id} studentId={student.id} session={session}><TutorProvider key={student.id} studentId={student.id} session={session}><Outlet /></TutorProvider></CodingProvider></AssessmentProvider></ProfileContext.Provider>}
    </main>
    <footer className="site-footer"><span>PlacementPilot AI</span><span>Preparation with perspective.</span></footer>
  </div>;
}
