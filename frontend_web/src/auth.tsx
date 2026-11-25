import { createContext, useContext, useSyncExternalStore, type ReactNode } from 'react';
import { StudentSession } from './api';

const Context = createContext<StudentSession | null>(null);
export function AuthProvider({ session, children }: { session: StudentSession; children: ReactNode }) {
  return <Context.Provider value={session}>{children}</Context.Provider>;
}
export function useSession() {
  const session = useContext(Context);
  if (!session) throw new Error('Missing authentication provider');
  const snapshot = useSyncExternalStore(session.subscribe, session.getSnapshot);
  return { session, ...snapshot };
}
