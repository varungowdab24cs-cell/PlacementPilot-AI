import { useEffect, useState } from 'react';
import { ApiError, isCancelled } from './api';

export function useResource<T>(load: (signal: AbortSignal) => Promise<T>, revision = 0) {
  const [state, setState] = useState<{ data?: T; error?: string; loading: boolean }>({ loading: true });
  useEffect(() => {
    const controller = new AbortController(); setState({ loading: true });
    load(controller.signal).then(data => {
      if (!controller.signal.aborted) setState({ data, loading: false });
    }).catch(error => {
      if (!controller.signal.aborted && !isCancelled(error)) setState({ loading: false,
        error: error instanceof ApiError ? error.message : 'Unable to load this section.' });
    });
    return () => controller.abort();
  }, [load, revision]);
  return state;
}
