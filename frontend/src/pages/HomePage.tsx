import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ApiClientError,
  createWorkflow,
  deleteWorkflow,
  listWorkflows,
} from '../api/client';
import type { WorkflowSummary } from '../api/types';
import { useAppStore } from '../store/useAppStore';

/**
 * Home page (req.md section 6.1).
 *
 * Shows:
 * - Backend status banner.
 * - Workflow card list with create / edit / run / delete actions.
 * - Recent 10 runs placeholder (wired in Phase 4.3 once Run logging lands).
 * - Quick links to Provider / MCP / Skill / Settings management pages.
 */

const STATUS_LABELS: Record<string, string> = {
  pending: '等待中',
  running: '运行中',
  success: '成功',
  failed: '失败',
  cancelled: '已取消',
  waiting_for_confirmation: '待确认',
};

const STATUS_CLASSES: Record<string, string> = {
  pending: 'bg-slate-100 text-slate-600',
  running: 'bg-amber-100 text-amber-700',
  success: 'bg-emerald-100 text-emerald-700',
  failed: 'bg-rose-100 text-rose-700',
  cancelled: 'bg-slate-100 text-slate-600',
  waiting_for_confirmation: 'bg-sky-100 text-sky-700',
};

function formatDateTime(value: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export default function HomePage() {
  const navigate = useNavigate();

  const health = useAppStore((s) => s.backendHealth);
  const version = useAppStore((s) => s.backendVersion);
  const workspace = useAppStore((s) => s.backendWorkspaceDir);
  const backendError = useAppStore((s) => s.backendError);

  const [workflows, setWorkflows] = useState<WorkflowSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [createName, setCreateName] = useState('');
  const [createDescription, setCreateDescription] = useState('');
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const [deletingId, setDeletingId] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const data = await listWorkflows();
      setWorkflows(data);
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.detail
          : err instanceof Error
            ? err.message
            : '加载工作流列表失败';
      setLoadError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const openCreate = () => {
    setCreateName('');
    setCreateDescription('');
    setCreateError(null);
    setCreateOpen(true);
  };

  const closeCreate = () => {
    if (creating) return;
    setCreateOpen(false);
  };

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (creating) return;
    const name = createName.trim();
    if (!name) {
      setCreateError('请填写工作流名称');
      return;
    }
    setCreating(true);
    setCreateError(null);
    try {
      const created = await createWorkflow({
        name,
        description: createDescription.trim(),
        nodes: [],
        edges: [],
        variables: {},
      });
      setCreateOpen(false);
      navigate(`/workflows/${created.id}`);
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.detail
          : err instanceof Error
            ? err.message
            : '创建失败';
      setCreateError(msg);
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (workflow: WorkflowSummary) => {
    const ok = window.confirm(
      `确定要删除工作流「${workflow.name}」吗？该操作不可撤销。`,
    );
    if (!ok) return;
    setDeletingId(workflow.id);
    try {
      await deleteWorkflow(workflow.id);
      setWorkflows((prev) => prev.filter((w) => w.id !== workflow.id));
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.detail
          : err instanceof Error
            ? err.message
            : '删除失败';
      window.alert(msg);
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="h-full overflow-y-auto p-8">
      <div className="mx-auto max-w-6xl space-y-6">
        {/* Backend status banner */}
        <section className="rounded-lg border bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <h1 className="text-xl font-semibold">系统状态</h1>
            <span
              className={`rounded-full px-3 py-1 text-xs font-medium ${
                health === 'ok'
                  ? 'bg-emerald-100 text-emerald-700'
                  : health === 'error'
                    ? 'bg-rose-100 text-rose-700'
                    : 'bg-slate-100 text-slate-600'
              }`}
            >
              {health === 'ok'
                ? `后端在线 v${version}`
                : health === 'error'
                  ? '后端离线'
                  : '检测中'}
            </span>
          </div>
          {workspace && (
            <p className="mt-2 text-sm text-slate-600">
              工作目录：
              <code className="rounded bg-slate-100 px-1.5">{workspace}</code>
            </p>
          )}
          {health === 'error' && backendError && (
            <p className="mt-2 text-sm text-rose-600">{backendError}</p>
          )}
        </section>

        {/* Workflow list */}
        <section className="rounded-lg border bg-white p-6 shadow-sm">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold">工作流</h2>
              <p className="text-xs text-slate-500">
                创建、编辑和运行你的 AI 工作流
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={refresh}
                className="rounded-md border px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-50"
                disabled={loading}
              >
                刷新
              </button>
              <button
                type="button"
                onClick={openCreate}
                className="rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-dark"
              >
                新建工作流
              </button>
            </div>
          </div>

          {loadError && (
            <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {loadError}
            </div>
          )}

          {loading ? (
            <p className="py-8 text-center text-sm text-slate-500">加载中…</p>
          ) : workflows.length === 0 ? (
            <div className="rounded-md border border-dashed border-slate-300 bg-slate-50 px-4 py-10 text-center">
              <p className="text-sm text-slate-500">还没有工作流</p>
              <button
                type="button"
                onClick={openCreate}
                className="mt-3 rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-dark"
              >
                创建第一个工作流
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {workflows.map((wf) => {
                const statusKey = wf.last_run_status ?? '';
                const statusLabel = wf.last_run_status
                  ? STATUS_LABELS[wf.last_run_status] ?? wf.last_run_status
                  : '尚未运行';
                const statusClass = wf.last_run_status
                  ? STATUS_CLASSES[wf.last_run_status] ??
                    'bg-slate-100 text-slate-600'
                  : 'bg-slate-100 text-slate-500';
                return (
                  <article
                    key={wf.id}
                    className="flex flex-col rounded-lg border bg-white p-4 shadow-sm transition-shadow hover:shadow-md"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <h3
                          className="truncate text-base font-semibold text-slate-900"
                          title={wf.name}
                        >
                          {wf.name}
                        </h3>
                        <p className="mt-0.5 text-xs text-slate-400">
                          ID: <code>{wf.id}</code> · v{wf.version}
                        </p>
                      </div>
                      <span
                        className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${statusClass}`}
                        title={statusKey}
                      >
                        {statusLabel}
                      </span>
                    </div>

                    <p
                      className="mt-2 line-clamp-2 min-h-[2.5rem] text-sm text-slate-600"
                      title={wf.description}
                    >
                      {wf.description || (
                        <span className="text-slate-400">（暂无描述）</span>
                      )}
                    </p>

                    <dl className="mt-3 grid grid-cols-2 gap-y-1 text-xs text-slate-500">
                      <dt>节点</dt>
                      <dd className="text-right text-slate-700">
                        {wf.node_count}
                      </dd>
                      <dt>连线</dt>
                      <dd className="text-right text-slate-700">
                        {wf.edge_count}
                      </dd>
                      <dt>创建</dt>
                      <dd className="text-right text-slate-700">
                        {formatDateTime(wf.created_at)}
                      </dd>
                      <dt>更新</dt>
                      <dd className="text-right text-slate-700">
                        {formatDateTime(wf.updated_at)}
                      </dd>
                      <dt>最近运行</dt>
                      <dd className="text-right text-slate-700">
                        {formatDateTime(wf.last_run_at)}
                      </dd>
                    </dl>

                    <div className="mt-4 flex items-center justify-end gap-2">
                      <Link
                        to={`/workflows/${wf.id}`}
                        className="rounded-md border px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        编辑
                      </Link>
                      <Link
                        to={`/workflows/${wf.id}?action=run`}
                        className="rounded-md bg-brand px-2.5 py-1 text-xs font-medium text-white hover:bg-brand-dark"
                      >
                        运行
                      </Link>
                      <button
                        type="button"
                        onClick={() => handleDelete(wf)}
                        disabled={deletingId === wf.id}
                        className="rounded-md border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50 disabled:opacity-50"
                      >
                        {deletingId === wf.id ? '删除中…' : '删除'}
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>

        {/* Quick links */}
        <section className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <Link
            to="/providers"
            className="rounded-lg border bg-white p-5 shadow-sm transition-shadow hover:shadow-md"
          >
            <h3 className="font-semibold">Provider 配置</h3>
            <p className="mt-1 text-sm text-slate-500">
              管理 OpenAI / Anthropic 兼容 Provider
            </p>
          </Link>
          <Link
            to="/mcp-tools"
            className="rounded-lg border bg-white p-5 shadow-sm transition-shadow hover:shadow-md"
          >
            <h3 className="font-semibold">MCP 工具管理</h3>
            <p className="mt-1 text-sm text-slate-500">查看和测试内置工具</p>
          </Link>
          <Link
            to="/skills"
            className="rounded-lg border bg-white p-5 shadow-sm transition-shadow hover:shadow-md"
          >
            <h3 className="font-semibold">Skill 管理</h3>
            <p className="mt-1 text-sm text-slate-500">查看内置技能模板</p>
          </Link>
          <Link
            to="/settings"
            className="rounded-lg border bg-white p-5 shadow-sm transition-shadow hover:shadow-md"
          >
            <h3 className="font-semibold">系统设置</h3>
            <p className="mt-1 text-sm text-slate-500">
              工作目录、加密 Key 等
            </p>
          </Link>
        </section>

        {/* Recent runs placeholder */}
        <section className="rounded-lg border bg-white p-6 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-lg font-semibold">最近运行</h2>
            <Link
              to="/runs"
              className="text-xs text-brand hover:underline"
            >
              查看全部 →
            </Link>
          </div>
          <p className="text-sm text-slate-500">
            最近 10 次运行记录将在执行引擎和 Run 日志接入后显示。
          </p>
        </section>
      </div>

      {/* Create workflow modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="w-full max-w-md rounded-lg bg-white shadow-xl">
            <form onSubmit={submitCreate}>
              <div className="border-b px-5 py-3">
                <h3 className="text-base font-semibold text-slate-900">
                  新建工作流
                </h3>
              </div>
              <div className="space-y-4 px-5 py-4">
                <div>
                  <label className="mb-1 block text-sm font-medium text-slate-700">
                    名称<span className="text-rose-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={createName}
                    onChange={(e) => setCreateName(e.target.value)}
                    placeholder="例如：AI 视频创作"
                    autoFocus
                    maxLength={256}
                    className="w-full rounded-md border px-3 py-2 text-sm focus:border-brand focus:outline-none focus:ring-1 focus:ring-brand"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-medium text-slate-700">
                    描述
                  </label>
                  <textarea
                    value={createDescription}
                    onChange={(e) => setCreateDescription(e.target.value)}
                    placeholder="可选，简要说明这个工作流的用途"
                    rows={3}
                    className="w-full resize-none rounded-md border px-3 py-2 text-sm focus:border-brand focus:outline-none focus:ring-1 focus:ring-brand"
                  />
                </div>
                {createError && (
                  <p className="text-sm text-rose-600">{createError}</p>
                )}
              </div>
              <div className="flex items-center justify-end gap-2 border-t bg-slate-50 px-5 py-3">
                <button
                  type="button"
                  onClick={closeCreate}
                  disabled={creating}
                  className="rounded-md border px-3 py-1.5 text-sm text-slate-700 hover:bg-white disabled:opacity-50"
                >
                  取消
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-dark disabled:opacity-50"
                >
                  {creating ? '创建中…' : '创建并打开'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
