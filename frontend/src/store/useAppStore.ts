import { create } from 'zustand';

export type HealthStatus = 'unknown' | 'checking' | 'ok' | 'error';

interface AppState {
  backendHealth: HealthStatus;
  backendVersion: string;
  backendWorkspaceDir: string;
  backendError: string;
  setBackendHealth: (
    status: HealthStatus,
    payload?: { version?: string; workspaceDir?: string; error?: string },
  ) => void;
}

export const useAppStore = create<AppState>((set) => ({
  backendHealth: 'unknown',
  backendVersion: '',
  backendWorkspaceDir: '',
  backendError: '',
  setBackendHealth: (status, payload = {}) =>
    set({
      backendHealth: status,
      backendVersion: payload.version ?? '',
      backendWorkspaceDir: payload.workspaceDir ?? '',
      backendError: payload.error ?? '',
    }),
}));
