import { useAppStore } from '../store/useAppStore';

/**
 * Compact pill that shows whether the FastAPI backend is reachable.
 *
 * Mounted in the top navigation so users always see the live status. The
 * underlying state is populated by `useBackendHealth` in `App.tsx`.
 */
export default function HealthBadge() {
  const status = useAppStore((s) => s.backendHealth);
  const version = useAppStore((s) => s.backendVersion);
  const error = useAppStore((s) => s.backendError);

  const tone =
    status === 'ok'
      ? 'bg-emerald-100 text-emerald-700 ring-emerald-200'
      : status === 'error'
        ? 'bg-rose-100 text-rose-700 ring-rose-200'
        : 'bg-slate-100 text-slate-600 ring-slate-200';

  const dot =
    status === 'ok'
      ? 'bg-emerald-500'
      : status === 'error'
        ? 'bg-rose-500'
        : 'bg-slate-400';

  const label =
    status === 'ok'
      ? `后端在线 v${version || '?'}`
      : status === 'error'
        ? '后端离线'
        : status === 'checking'
          ? '检测中…'
          : '未连接';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ${tone}`}
      title={status === 'error' && error ? error : undefined}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} aria-hidden />
      {label}
    </span>
  );
}
