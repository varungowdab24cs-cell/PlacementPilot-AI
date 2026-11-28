import { Analytics } from './pages/Analytics';
import { TutorPage } from './pages/TutorPage';
import { CodingPractice } from './pages/CodingPractice';
import { LearningPathPage } from './pages/LearningPath';
import { Navigate, Route, Routes, useLocation, Link } from 'react-router-dom';
import { StudentSession, safeDestination } from './api';
import { AuthProvider, useSession } from './auth';
import { AuthPage } from './pages/AuthPage';
import { Dashboard } from './pages/Dashboard';
import { Assessments } from './pages/Assessments';
import { ProfilePage } from './pages/ProfilePage';
import { Brand, Shell } from './shell';

function Protected() {
  const { authenticated, generation, ended } = useSession(); const location = useLocation();
  return authenticated ? <Shell key={generation} /> :
    <Navigate to={ended === 'logout' ? '/sign-in' : `/sign-in?returnTo=${encodeURIComponent(safeDestination(location.pathname + location.search))}`} replace />;
}
function UnknownPage() {
  return <main className="not-found"><Brand /><h1>Page not found</h1><p>This address is not available in this app.</p><Link className="button primary" to="/dashboard">Go to dashboard</Link></main>;
}
export function App({ session }: { session: StudentSession }) {
  return <AuthProvider session={session}><Routes>
    <Route path="/" element={<Navigate to="/dashboard" replace />} />
    <Route path="/sign-in" element={<AuthPage key="sign-in" />} />
    <Route path="/register" element={<AuthPage key="register" register />} />
    <Route element={<Protected />}><Route path="/analytics" element={<Analytics />} /><Route path="/ai-tutor" element={<TutorPage />} /><Route path="/coding-practice" element={<CodingPractice />} /><Route path="/learning-path" element={<LearningPathPage />} /><Route path="/dashboard" element={<Dashboard />} /><Route path="/profile" element={<ProfilePage />} /><Route path="/assessments" element={<Assessments />} /></Route>
    <Route path="*" element={<UnknownPage />} />
  </Routes></AuthProvider>;
}
