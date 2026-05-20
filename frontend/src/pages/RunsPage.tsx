import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listRuns, cancelRun } from '../api/client';
import type { RunSummary } from '../api/types';

const STATUS_COLORS: Record<string, string> = {
  success: 'bg-green-100 text-green-800',
  failed: 'bg-red-100 text-red-800',
  running: 'bg-blue-100 text-blue-800',
  paused: 'bg-yellow-100 text-yellow-800',
  cancelled: 'bg-slate-100 text-slate-600',
  pending: 'bg-slate-100 text-slate-600',
};

function StatusBadge({ status }: { status: string }) {
  const cls = STATUS_COLORS[status] ?? 'bg-slate-100 text-slate-600';
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${cls}`}>
      {status}
    </span>
  );
}

function formatTime(iso: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function formatDuration(start: string | null, end: string | null): string {
  if (!start || !end) return '—';
  const ms = new Date(end).getTime() - new Date(start).getTime();
  if (ms < 1000) return `${ms}ms`;
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`;
  return `${(ms / 60_000).toFixed(1)}min`;
}

export default function RunsPage() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('');

  const fetchRuns = async () => {
    setLoading(true);
    setError('');
    try {
      const params: Record<string, string | number> = { limit: 50 };
      if (statusFilter) params.status = statusFilter;
      const data = await listRuns(params as Parameters<typeof listRuns>[0]);
      setRuns(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRuns();
  }, [statusFilter]);

  const handleCancel = async (runId: string) => {
    try {
      await cancelRun(runId);
      fetchRuns();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '取消失败');
    }
  };

  return (
    <div className="h-full overflow-y-auto p-8">
      <div className="mx-auto max-w-6xl">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-semibold">运行记录</h1>
          <div className="flex items-center gap-3">
            <select
              className="rounded border px-2 py-1 text-sm"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="按状态筛选"
            >
              <option value="">全部状态</option>
              <option value="success">成功</option>
              <option value="failed">失败</option>
              <option value="running">运行中</option>
              <option value="paused">暂停</option>
              <option value="cancelled">已取消</option>
            </select>
            <button
              onClick={fetchRuns}
              className="rounded bg-slate-100 px-3 py-1 text-sm hover:bg-slate-200"
            >
              刷新
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="mt-8 text-center text-slate-500">加载中...</div>
        ) : runs.length === 0 ? (
          <div className="mt-8 text-center text-slate-500">
            暂无运行记录
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b text-slate-500">
                  <th className="pb-2 pr-4 font-medium">Run ID</th>
                  <th className="pb-2 pr-4 font-medium">状态</th>
                  <th className="pb-2 pr-4 font-medium">开始时间</th>
                  <th className="pb-2 pr-4 font-medium">耗时</th>
                  <th className="pb-2 pr-4 font-medium">Tokens</th>
                  <th className="pb-2 pr-4 font-medium">工具调用</th>
                  <th className="pb-2 pr-4 font-medium">节点数</th>
                  <th className="pb-2 font-medium">操作</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr key={run.id} className="border-b hover:bg-slate-50">
                    <td className="py-2 pr-4">
                      <Link
                        to={`/runs/${run.id}`}
                        className="text-brand hover:underline"
                      >
                        {run.id.slice(0, 16)}…
                      </Link>
                    </td>
                    <td className="py-2 pr-4">
                      <StatusBadge status={run.status} />
                    </td>
                    <td className="py-2 pr-4 text-slate-600">
                      {formatTime(run.started_at)}
                    </td>
                    <td className="py-2 pr-4 text-slate-600">
                      {formatDuration(run.started_at, run.ended_at)}
                    </td>
                    <td className="py-2 pr-4 tabular-nums text-slate-600">
                      {run.total_input_tokens + run.total_output_tokens}
                    </td>
                    <td className="py-2 pr-4 tabular-nums text-slate-600">
                      {run.total_tool_calls}
                    </td>
                    <td className="py-2 pr-4 tabular-nums text-slate-600">
                      {run.node_run_count}
                    </td>
                    <td className="py-2">
                      <div className="flex gap-2">
                        <Link
                          to={`/runs/${run.id}`}
                          className="text-xs text-brand hover:underline"
                        >
                          详情
                        </Link>
                        {(run.status === 'running' || run.status === 'paused') && (
                          <button
                            onClick={() => handleCancel(run.id)}
                            className="text-xs text-red-600 hover:underline"
                          >
                            取消
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
