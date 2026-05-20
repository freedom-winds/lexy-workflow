import { useEffect } from 'react';
import { ApiClientError, getHealth } from '../api/client';
import { useAppStore } from '../store/useAppStore';

/**
 * Polls `/api/health` and keeps `useAppStore` in sync.
 *
 * The first attempt fires on mount; subsequent attempts run on the supplied
 * interval (default 15 s) so the navigation badge reflects the live state of
 * the FastAPI backend.
 */
export function useBackendHealth(intervalMs = 15_000): void {
  const setHealth = useAppStore((s) => s.setBackendHealth);

  useEffect(() => {
    let cancelled = false;

    async function check(): Promise<void> {
      if (!cancelled) {
        // Avoid flicker between ok and checking — only show "checking"
        // when we have nothing yet.
        const current = useAppStore.getState().backendHealth;
        if (current === 'unknown') {
          setHealth('checking');
        }
      }
      try {
        const res = await getHealth();
        if (cancelled) return;
        setHealth('ok', {
          version: res.version,
          workspaceDir: res.workspace_dir,
        });
      } catch (err) {
        if (cancelled) return;
        const message =
          err instanceof ApiClientError ? err.detail : '后端不可达';
        setHealth('error', { error: message });
      }
    }

    void check();
    const handle = window.setInterval(check, intervalMs);
    return () => {
      cancelled = true;
      window.clearInterval(handle);
    };
  }, [setHealth, intervalMs]);
}
