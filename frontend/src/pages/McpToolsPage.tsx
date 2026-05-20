import { useEffect, useState } from 'react';
import { api } from '../api/client';

interface ToolSummary {
  tool_id: string;
  name: string;
  description: string;
  category: string;
  is_high_risk: boolean;
  requires_confirmation: boolean;
  enabled: boolean;
}

interface ToolDetail extends ToolSummary {
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
}

interface ToolCallRecord {
  id: string;
  tool_id: string;
  run_id: string | null;
  success: boolean;
  error: string | null;
  duration_ms: number;
  called_at: string;
  input_params: Record<string, unknown>;
}

const CATEGORY_LABELS: Record<string, string> = {
  browser: '浏览器',
  filesystem: '文件系统',
  http: '网络',
  shell: '命令行',
  image: '图片',
  tts: '语音',
  video: '视频',
  code: '代码',
};

function CategoryBadge({ category }: { category: string }) {
  const colors: Record<string, string> = {
    browser: 'bg-blue-100 text-blue-700',
    filesystem: 'bg-green-100 text-green-700',
    http: 'bg-purple-100 text-purple-700',
    shell: 'bg-red-100 text-red-700',
    image: 'bg-pink-100 text-pink-700',
    tts: 'bg-amber-100 text-amber-700',
    video: 'bg-indigo-100 text-indigo-700',
    code: 'bg-cyan-100 text-cyan-700',
  };
  const cls = colors[category] ?? 'bg-slate-100 text-slate-600';
  return (
    <span className={`inline-block rounded px-1.5 py-0.5 text-xs font-medium ${cls}`}>
      {CATEGORY_LABELS[category] ?? category}
    </span>
  );
}

function ToolCard({
  tool,
  onSelect,
}: {
  tool: ToolSummary;
  onSelect: (id: string) => void;
}) {
  return (
    <div
      className="cursor-pointer rounded border bg-white p-4 transition hover:border-brand hover:shadow-sm"
      onClick={() => onSelect(tool.tool_id)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === 'Enter' && onSelect(tool.tool_id)}
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-medium">{tool.name}</span>
          <CategoryBadge category={tool.category} />
        </div>
        <div className="flex items-center gap-2">
          {tool.is_high_risk && (
            <span className="rounded bg-red-100 px-1.5 py-0.5 text-xs text-red-700">
              高风险
            </span>
          )}
          {tool.requires_confirmation && (
            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-700">
              需确认
            </span>
          )}
        </div>
      </div>
      <p className="mt-1 text-sm text-slate-500">{tool.description}</p>
      <p className="mt-1 text-xs text-slate-400 font-mono">{tool.tool_id}</p>
    </div>
  );
}

function ToolDetailPanel({
  toolId,
  onClose,
}: {
  toolId: string;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<ToolDetail | null>(null);
  const [calls, setCalls] = useState<ToolCallRecord[]>([]);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{
    success: boolean;
    output?: unknown;
    error?: string | null;
    duration_ms?: number;
  } | null>(null);
  const [testParams, setTestParams] = useState('{}');

  useEffect(() => {
    api.get<ToolDetail>(`/mcp/tools/${toolId}`).then((r) => setDetail(r.data));
    api
      .get<ToolCallRecord[]>('/mcp/calls', { params: { tool_id: toolId, limit: 10 } })
      .then((r) => setCalls(r.data));
  }, [toolId]);

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const params = JSON.parse(testParams);
      const { data } = await api.post(`/mcp/tools/${toolId}/test`, { params });
      setTestResult(data);
      // Refresh calls
      const { data: newCalls } = await api.get<ToolCallRecord[]>('/mcp/calls', {
        params: { tool_id: toolId, limit: 10 },
      });
      setCalls(newCalls);
    } catch (e: unknown) {
      setTestResult({
        success: false,
        error: e instanceof Error ? e.message : '测试失败',
      });
    } finally {
      setTesting(false);
    }
  };

  if (!detail) {
    return (
      <div className="flex h-full items-center justify-center text-slate-500">
        加载中...
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="flex items-center justify-between border-b p-4">
        <div>
          <h2 className="text-lg font-semibold">{detail.name}</h2>
          <p className="text-sm text-slate-500 font-mono">{detail.tool_id}</p>
        </div>
        <button
          onClick={onClose}
          className="rounded px-3 py-1 text-sm hover:bg-slate-100"
        >
          关闭
        </button>
      </div>

      <div className="p-4 space-y-4">
        {/* Meta */}
        <div className="flex flex-wrap gap-2">
          <CategoryBadge category={detail.category} />
          {detail.is_high_risk && (
            <span className="rounded bg-red-100 px-2 py-0.5 text-xs text-red-700">高风险</span>
          )}
          {detail.requires_confirmation && (
            <span className="rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-700">需确认</span>
          )}
          <span
            className={`rounded px-2 py-0.5 text-xs ${
              detail.enabled ? 'bg-green-100 text-green-700' : 'bg-slate-100 text-slate-500'
            }`}
          >
            {detail.enabled ? '已启用' : '已禁用'}
          </span>
        </div>

        <p className="text-sm text-slate-600">{detail.description}</p>

        {/* Input Schema */}
        <div>
          <h3 className="text-sm font-medium text-slate-700">输入 Schema</h3>
          <pre className="mt-1 max-h-40 overflow-auto rounded bg-slate-50 p-2 text-xs">
            {JSON.stringify(detail.input_schema, null, 2)}
          </pre>
        </div>

        {/* Output Schema */}
        <div>
          <h3 className="text-sm font-medium text-slate-700">输出 Schema</h3>
          <pre className="mt-1 max-h-40 overflow-auto rounded bg-slate-50 p-2 text-xs">
            {JSON.stringify(detail.output_schema, null, 2)}
          </pre>
        </div>

        {/* Test */}
        <div className="rounded border p-3">
          <h3 className="text-sm font-medium text-slate-700">测试调用</h3>
          <textarea
            className="mt-2 w-full rounded border p-2 text-xs font-mono"
            rows={3}
            value={testParams}
            onChange={(e) => setTestParams(e.target.value)}
            placeholder='{"key": "value"}'
          />
          <button
            onClick={handleTest}
            disabled={testing}
            className="mt-2 rounded bg-brand px-3 py-1 text-sm text-white hover:bg-brand-dark disabled:opacity-50"
          >
            {testing ? '执行中...' : '测试'}
          </button>

          {testResult && (
            <div
              className={`mt-2 rounded p-2 text-xs ${
                testResult.success ? 'bg-green-50 text-green-800' : 'bg-red-50 text-red-800'
              }`}
            >
              <div className="font-medium">
                {testResult.success ? '成功' : '失败'}
                {testResult.duration_ms != null && (
                  <span className="ml-2 text-slate-500">
                    {testResult.duration_ms.toFixed(1)}ms
                  </span>
                )}
              </div>
              {testResult.error && <div className="mt-1">{testResult.error}</div>}
              {testResult.output != null && (
                <pre className="mt-1 max-h-32 overflow-auto">
                  {JSON.stringify(testResult.output, null, 2)}
                </pre>
              )}
            </div>
          )}
        </div>

        {/* Recent calls */}
        <div>
          <h3 className="text-sm font-medium text-slate-700">
            最近调用记录 ({calls.length})
          </h3>
          {calls.length === 0 ? (
            <p className="mt-1 text-xs text-slate-400">暂无调用记录</p>
          ) : (
            <div className="mt-2 space-y-1">
              {calls.map((c) => (
                <div
                  key={c.id}
                  className="flex items-center justify-between rounded bg-slate-50 px-2 py-1 text-xs"
                >
                  <div className="flex items-center gap-2">
                    <span
                      className={`h-2 w-2 rounded-full ${
                        c.success ? 'bg-green-500' : 'bg-red-500'
                      }`}
                    />
                    <span className="text-slate-600">
                      {new Date(c.called_at).toLocaleString('zh-CN')}
                    </span>
                  </div>
                  <span className="text-slate-400">{c.duration_ms.toFixed(0)}ms</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function McpToolsPage() {
  const [tools, setTools] = useState<ToolSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [selectedToolId, setSelectedToolId] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    const params = categoryFilter ? { category: categoryFilter } : undefined;
    api
      .get<ToolSummary[]>('/mcp/tools', { params })
      .then((r) => {
        setTools(r.data);
        setError('');
      })
      .catch((e) => setError(e.message ?? '加载失败'))
      .finally(() => setLoading(false));
  }, [categoryFilter]);

  const categories: string[] = [...new Set(tools.map((t) => t.category))];

  return (
    <div className="flex h-full">
      {/* Left: tool list */}
      <div className="flex-1 overflow-y-auto border-r p-6">
        <div className="mx-auto max-w-3xl">
          <div className="flex items-center justify-between">
            <h1 className="text-xl font-semibold">MCP 工具</h1>
            <select
              className="rounded border px-2 py-1 text-sm"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              aria-label="按分类筛选"
            >
              <option value="">全部分类</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {CATEGORY_LABELS[c] ?? c}
                </option>
              ))}
            </select>
          </div>

          {error && (
            <div className="mt-4 rounded bg-red-50 p-3 text-sm text-red-700">{error}</div>
          )}

          {loading ? (
            <div className="mt-8 text-center text-slate-500">加载中...</div>
          ) : (
            <div className="mt-4 space-y-3">
              {tools.map((tool) => (
                <ToolCard
                  key={tool.tool_id}
                  tool={tool}
                  onSelect={setSelectedToolId}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Right: detail panel */}
      {selectedToolId && (
        <div className="w-[420px] border-l bg-white">
          <ToolDetailPanel
            toolId={selectedToolId}
            onClose={() => setSelectedToolId(null)}
          />
        </div>
      )}
    </div>
  );
}
