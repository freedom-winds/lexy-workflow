import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { getRun, cancelRun, retryFailedNode, getRunLogs } from '../api/client';
import type { RunDetail, NodeRunDetail } from '../api/types';

const STATUS_COLORS: Record<string, string> = {
  success: 'bg-green-100 text-green-800',
  failed: 'bg-red-100 text-red-800',
  running: 'bg-blue-100 text-blue-800',
  paused: 'bg-yellow-100 text-yellow-800',
  cancelled: 'bg-slate-100 text-slate-600',
  pending: 'bg-slate-100 text-slate-600',
  skipped: 'bg-slate-100 text-slate-500',
  waiting_for_confirmation: 'bg-amber-100 text-amber-800',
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
  return new Date(iso).toLocaleString('zh-CN');
}

function JsonBlock({ data, label }: { data: unknown; label: string }) {
  const [open, setOpen] = useState(false);
  if (!data || (typeof data === 'object' && Object.keys(data as object).length === 0)) {
    return null;
  }
  return (
    <div className="mt-2">
      <button
        onClick={() => setOpen(!open)}
        className="text-xs text-brand hover:underline"
      >
        {open ? '收起' : '展开'} {label}
      </button>
      {open && (
        <pre className="mt-1 max-h-64 overflow-auto rounded bg-slate-50 p-2 text-xs">
          {JSON.stringify(data, null, 2)}
        </pre>
      )}
    </div>
  );
}

function NodeRunCard({ nr }: { nr: NodeRunDetail }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded border bg-white p-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <StatusBadge status={nr.status} />
          <span className="font-medium">{nr.node_name || nr.node_id}</span>
          <span className="text-xs text-slate-400">{nr.node_type}</span>
        </div>
        <div className="flex items-center gap-4 text-xs text-slate-500">
          {nr.duration_ms > 0 && <span>{nr.duration_ms.toFixed(0)}ms</span>}
          {(nr.input_tokens > 0 || nr.output_tokens > 0) && (
            <span>{nr.input_tokens + nr.output_tokens} tokens</span>
          )}
          <button
            onClick={() => setExpanded(!expanded)}
            className="text-brand hover:underline"
          >
            {expanded ? '收起' : '详情'}
          </button>
        </div>
      </div>

      {nr.error && (
        <div className="mt-2 rounded bg-red-50 p-2 text-xs text-red-700">
          {nr.error}
        </div>
      )}

      {expanded && (
        <div className="mt-3 space-y-1 text-xs text-slate-600">
          <div className="grid grid-cols-2 gap-2">
            <div>开始: {formatTime(nr.started_at)}</div>
            <div>结束: {formatTime(nr.ended_at)}</div>
            {nr.model_provider && <div>Provider: {nr.model_provider}</div>}
            {nr.model_name && <div>Model: {nr.model_name}</div>}
          </div>

          <JsonBlock data={nr.input_data} label="输入数据" />
          <JsonBlock data={nr.output_data} label="输出数据" />
          <JsonBlock data={nr.rendered_prompt} label="渲染后 Prompt" />
          <JsonBlock data={nr.model_request} label="模型请求" />
          <JsonBlock data={nr.model_response} label="模型响应" />

          {nr.tool_calls.length > 0 && (
            <JsonBlock data={nr.tool_calls} label={`工具调用 (${nr.tool_calls.length})`} />
          )}

          {nr.error_stack && (
            <div className="mt-2">
              <span className="text-xs text-slate-500">错误堆栈:</span>
              <pre className="mt-1 max-h-32 overflow-auto rounded bg-red-50 p-2 text-xs text-red-700">
                {nr.error_stack}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function RunDetailPage() {
  const { runId } = useParams<{ runId: string }>();
  const [run, setRun] = useState<RunDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchRun = async () => {
    if (!runId) return;
    setLoading(true);
    setError('');
    try {
      const data = await getRun(runId);
      setRun(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRun();
  }, [runId]);

  const handleCancel = async () => {
    if (!runId) return;
    try {
      await cancelRun(runId);
      fetchRun();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '取消失败');
    }
  };

  const handleRetry = async () => {
    if (!runId) return;
    try {
      await retryFailedNode(runId);
      fetchRun();
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '重试失败');
    }
  };

  const handleDownloadLogs = async () => {
    if (!runId) return;
    try {
      const logs = await getRunLogs(runId);
      const blob = new Blob([JSON.stringify(logs, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `run_${runId}_logs.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '下载失败');
    }
  };

  const handleCopyLogs = async () => {
    if (!runId) return;
    try {
      const logs = await getRunLogs(runId);
      await navigator.clipboard.writeText(JSON.stringify(logs, null, 2));
      alert('已复制到剪贴板');
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : '复制失败');
    }
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center text-slate-500">
        加载中...
      </div>
    );
  }

  if (error) {
    return (
      <div className="h-full overflow-y-auto p-8">
        <div className="mx-auto max-w-5xl">
          <div className="rounded bg-red-50 p-4 text-red-700">{error}</div>
          <Link to="/runs" className="mt-4 inline-block text-sm text-brand hover:underline">
            ← 返回运行列表
          </Link>
        </div>
      </div>
    );
  }

  if (!run) return null;

  return (
    <div className="h-full overflow-y-auto p-8">
      <div className="mx-auto max-w-5xl">
        {/* Header */}
        <div className="flex items-center gap-3">
          <Link to="/runs" className="text-sm text-brand hover:underline">
            ← 运行列表
          </Link>
          <span className="text-slate-300">/</span>
          <span className="text-sm text-slate-500">{run.id}</span>
        </div>

        <div className="mt-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <h1 className="text-xl font-semibold">运行详情</h1>
            <StatusBadge status={run.status} />
          </div>
          <div className="flex items-center gap-2">
            {(run.status === 'running' || run.status === 'paused') && (
              <button
                onClick={handleCancel}
                className="rounded bg-red-50 px-3 py-1 text-sm text-red-700 hover:bg-red-100"
              >
                取消运行
              </button>
            )}
            {run.status === 'failed' && (
              <button
                onClick={handleRetry}
                className="rounded bg-amber-50 px-3 py-1 text-sm text-amber-700 hover:bg-amber-100"
              >
                重试失败节点
              </button>
            )}
            <button
              onClick={handleCopyLogs}
              className="rounded bg-slate-100 px-3 py-1 text-sm hover:bg-slate-200"
            >
              复制日志
            </button>
            <button
              onClick={handleDownloadLogs}
              className="rounded bg-slate-100 px-3 py-1 text-sm hover:bg-slate-200"
            >
              下载 JSON
            </button>
          </div>
        </div>

        {/* Summary stats */}
        <div className="mt-4 grid grid-cols-2 gap-4 rounded border bg-white p-4 sm:grid-cols-4">
          <div>
            <div className="text-xs text-slate-500">Workflow</div>
            <div className="mt-1 text-sm font-medium">
              <Link to={`/workflows/${run.workflow_id}`} className="text-brand hover:underline">
                {run.workflow_id.slice(0, 12)}…
              </Link>
              <span className="ml-1 text-xs text-slate-400">v{run.workflow_version}</span>
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500">开始时间</div>
            <div className="mt-1 text-sm">{formatTime(run.started_at)}</div>
          </div>
          <div>
            <div className="text-xs text-slate-500">总 Tokens</div>
            <div className="mt-1 text-sm tabular-nums">
              {run.total_input_tokens + run.total_output_tokens}
              <span className="ml-1 text-xs text-slate-400">
                (入{run.total_input_tokens} / 出{run.total_output_tokens})
              </span>
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500">工具调用</div>
            <div className="mt-1 text-sm tabular-nums">{run.total_tool_calls}</div>
          </div>
        </div>

        {run.error && (
          <div className="mt-4 rounded bg-red-50 p-3 text-sm text-red-700">
            <span className="font-medium">错误: </span>{run.error}
          </div>
        )}

        {/* Input data */}
        {Object.keys(run.input_data).length > 0 && (
          <div className="mt-4">
            <JsonBlock data={run.input_data} label="工作流输入数据" />
          </div>
        )}

        {/* Node runs */}
        <h2 className="mt-6 text-lg font-medium">
          节点执行 ({run.node_runs.length})
        </h2>
        <div className="mt-3 space-y-3">
          {run.node_runs.length === 0 ? (
            <div className="text-sm text-slate-500">暂无节点执行记录</div>
          ) : (
            run.node_runs.map((nr) => <NodeRunCard key={nr.id} nr={nr} />)
          )}
        </div>
      </div>
    </div>
  );
}
