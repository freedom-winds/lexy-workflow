/**
 * AI Agent node configuration panel (req.md §6.2.3).
 *
 * Renders the full set of configurable fields for an AI Agent node:
 * name, description, enabled, prompts, model config, MCP permissions,
 * skills, execution policy, and last-run info placeholders.
 *
 * This component receives the canonical WorkflowNode (with arbitrary
 * extra fields) and fires `onChange` with a partial update whenever the
 * user edits a field.
 */
import { useCallback, useEffect, useState } from 'react';
import { listProviders } from '../api/client';
import type { ModelRead, ProviderRead } from '../api/types';

// ---------- Types for the agent node config shape ----------

export interface AgentPromptConfig {
  system: string;
  user_template: string;
  negative: string;
}

export interface AgentModelConfig {
  provider_id: string;
  model: string;
  temperature: number;
  top_p: number;
  max_tokens: number;
  stream: boolean;
  reasoning_enabled: boolean;
  reasoning_effort: 'low' | 'medium' | 'high';
  thinking_budget_tokens: number;
}

export interface AgentMcpPermissions {
  allow: string[];
  require_confirmation: string[];
  max_tool_calls: number;
}

export interface AgentExecution {
  timeout_seconds: number;
  retry_count: number;
  on_error: 'stop_workflow' | 'continue' | 'skip_downstream' | 'retry';
}

export interface AgentNodeConfig {
  name?: string;
  description?: string;
  enabled?: boolean;
  input_mapping?: Record<string, string>;
  output_schema?: Record<string, unknown>;
  prompt?: AgentPromptConfig;
  model_config?: AgentModelConfig;
  skills?: string[];
  mcp_permissions?: AgentMcpPermissions;
  execution?: AgentExecution;
}

// ---------- Defaults ----------

const DEFAULT_PROMPT: AgentPromptConfig = {
  system: '',
  user_template: '',
  negative: '',
};

const DEFAULT_MODEL_CONFIG: AgentModelConfig = {
  provider_id: '',
  model: '',
  temperature: 0.7,
  top_p: 1,
  max_tokens: 4096,
  stream: true,
  reasoning_enabled: false,
  reasoning_effort: 'medium',
  thinking_budget_tokens: 0,
};

const DEFAULT_MCP: AgentMcpPermissions = {
  allow: [],
  require_confirmation: [],
  max_tool_calls: 5,
};

const DEFAULT_EXECUTION: AgentExecution = {
  timeout_seconds: 300,
  retry_count: 1,
  on_error: 'stop_workflow',
};

// ---------- Props ----------

interface AgentNodeConfigPanelProps {
  /** The node id (for display). */
  nodeId: string;
  /** Current config values (from WorkflowNode extra fields). */
  config: AgentNodeConfig;
  /** Called with partial updates to merge into the node. */
  onChange: (patch: Partial<AgentNodeConfig>) => void;
}

// ---------- Component ----------

export default function AgentNodeConfigPanel({
  nodeId,
  config,
  onChange,
}: AgentNodeConfigPanelProps) {
  const prompt = config.prompt ?? DEFAULT_PROMPT;
  const modelConfig = config.model_config ?? DEFAULT_MODEL_CONFIG;
  const mcpPerms = config.mcp_permissions ?? DEFAULT_MCP;
  const execution = config.execution ?? DEFAULT_EXECUTION;

  // Provider / model dropdown data
  const [providers, setProviders] = useState<ProviderRead[]>([]);
  const [loadingProviders, setLoadingProviders] = useState(false);

  useEffect(() => {
    setLoadingProviders(true);
    listProviders()
      .then(setProviders)
      .catch(() => {})
      .finally(() => setLoadingProviders(false));
  }, []);

  const selectedProvider = providers.find(
    (p) => p.id === modelConfig.provider_id,
  );
  const availableModels: ModelRead[] = selectedProvider?.models ?? [];
  const selectedModel = availableModels.find(
    (m) => m.name === modelConfig.model,
  );
  const capabilities = selectedModel?.capabilities;

  // -- field helpers --
  const updatePrompt = useCallback(
    (field: keyof AgentPromptConfig, value: string) => {
      onChange({ prompt: { ...prompt, [field]: value } });
    },
    [onChange, prompt],
  );

  const updateModelConfig = useCallback(
    (field: keyof AgentModelConfig, value: unknown) => {
      onChange({ model_config: { ...modelConfig, [field]: value } });
    },
    [onChange, modelConfig],
  );

  const updateExecution = useCallback(
    (field: keyof AgentExecution, value: unknown) => {
      onChange({ execution: { ...execution, [field]: value } });
    },
    [onChange, execution],
  );

  const updateMcp = useCallback(
    (field: keyof AgentMcpPermissions, value: unknown) => {
      onChange({ mcp_permissions: { ...mcpPerms, [field]: value } });
    },
    [onChange, mcpPerms],
  );

  /**
   * Unsupported-field marker: shows a small warning badge when the
   * selected model's capabilities indicate a feature is not supported.
   * Only shown when a model is actually selected (capabilities known).
   */
  function UnsupportedBadge({ supported }: { supported: boolean | undefined }) {
    if (supported === undefined || supported) return null;
    return (
      <span
        className="ml-1 inline-block rounded bg-amber-100 px-1 py-0.5 text-[9px] font-medium text-amber-700"
        title="Selected model may not support this feature"
      >
        不支持
      </span>
    );
  }

  return (
    <div className="space-y-5 text-xs">
      {/* -- Basic info -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">基本信息</h3>
        <div>
          <label className="block text-slate-500">节点 ID</label>
          <code className="mt-0.5 block rounded bg-slate-100 px-2 py-1 text-[11px] text-slate-600">
            {nodeId}
          </code>
        </div>
        <div>
          <label className="block text-slate-500">节点名称</label>
          <input
            type="text"
            value={config.name ?? ''}
            onChange={(e) => onChange({ name: e.target.value })}
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          />
        </div>
        <div>
          <label className="block text-slate-500">节点描述</label>
          <input
            type="text"
            value={config.description ?? ''}
            onChange={(e) => onChange({ description: e.target.value })}
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          />
        </div>
        <div className="flex items-center gap-2">
          <input
            type="checkbox"
            id="agent-enabled"
            checked={config.enabled !== false}
            onChange={(e) => onChange({ enabled: e.target.checked })}
            className="h-3.5 w-3.5 rounded border-slate-300"
          />
          <label htmlFor="agent-enabled" className="text-slate-600">
            启用状态
          </label>
        </div>
      </section>

      {/* -- Prompt -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">Prompt 配置</h3>
        <div>
          <label className="block text-slate-500">System Prompt</label>
          <textarea
            rows={3}
            value={prompt.system}
            onChange={(e) => updatePrompt('system', e.target.value)}
            placeholder="你是一个专业的 AI 助手…"
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          />
        </div>
        <div>
          <label className="block text-slate-500">User Prompt 模板</label>
          <textarea
            rows={3}
            value={prompt.user_template}
            onChange={(e) => updatePrompt('user_template', e.target.value)}
            placeholder="请根据 {{input.user_request}} 完成任务…"
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          />
          <p className="mt-0.5 text-[10px] text-slate-400">
            支持 {'{{variable}}'} 语法引用上游节点输出
          </p>
        </div>
        <div>
          <label className="block text-slate-500">负面约束 Prompt</label>
          <textarea
            rows={2}
            value={prompt.negative}
            onChange={(e) => updatePrompt('negative', e.target.value)}
            placeholder="不要编造事实，不要输出空泛口号…"
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          />
        </div>
      </section>

      {/* -- Model config -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">模型配置</h3>
        <div>
          <label className="block text-slate-500">模型 Provider</label>
          <select
            value={modelConfig.provider_id}
            onChange={(e) => {
              updateModelConfig('provider_id', e.target.value);
              // Reset model when provider changes
              updateModelConfig('model', '');
            }}
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          >
            <option value="">
              {loadingProviders ? '加载中…' : '— 选择 Provider —'}
            </option>
            {providers
              .filter((p) => p.enabled)
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.type})
                </option>
              ))}
          </select>
        </div>
        <div>
          <label className="block text-slate-500">模型名称</label>
          <select
            value={modelConfig.model}
            onChange={(e) => updateModelConfig('model', e.target.value)}
            disabled={!modelConfig.provider_id}
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none disabled:opacity-50"
          >
            <option value="">— 选择模型 —</option>
            {availableModels
              .filter((m) => m.enabled)
              .map((m) => (
                <option key={m.id} value={m.name}>
                  {m.display_name || m.name}
                </option>
              ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="block text-slate-500">temperature</label>
            <input
              type="number"
              min={0}
              max={2}
              step={0.1}
              value={modelConfig.temperature}
              onChange={(e) =>
                updateModelConfig('temperature', parseFloat(e.target.value) || 0)
              }
              className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-slate-500">top_p</label>
            <input
              type="number"
              min={0}
              max={1}
              step={0.05}
              value={modelConfig.top_p}
              onChange={(e) =>
                updateModelConfig('top_p', parseFloat(e.target.value) || 0)
              }
              className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-slate-500">max_tokens</label>
            <input
              type="number"
              min={1}
              max={200000}
              step={256}
              value={modelConfig.max_tokens}
              onChange={(e) =>
                updateModelConfig('max_tokens', parseInt(e.target.value) || 4096)
              }
              className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
            />
          </div>
          <div className="flex items-end gap-2 pb-1">
            <input
              type="checkbox"
              id="agent-stream"
              checked={modelConfig.stream}
              onChange={(e) => updateModelConfig('stream', e.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-300"
            />
            <label htmlFor="agent-stream" className="text-slate-600">
              stream
              <UnsupportedBadge supported={capabilities?.streaming} />
            </label>
          </div>
        </div>

        {/* Reasoning */}
        <div className="rounded border border-slate-100 bg-slate-50 p-2 space-y-2">
          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="agent-reasoning"
              checked={modelConfig.reasoning_enabled}
              onChange={(e) =>
                updateModelConfig('reasoning_enabled', e.target.checked)
              }
              className="h-3.5 w-3.5 rounded border-slate-300"
            />
            <label htmlFor="agent-reasoning" className="text-slate-600">
              reasoning_enabled
              <UnsupportedBadge supported={capabilities?.reasoning} />
            </label>
          </div>
          {modelConfig.reasoning_enabled && (
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-slate-500">reasoning_effort</label>
                <select
                  value={modelConfig.reasoning_effort}
                  onChange={(e) =>
                    updateModelConfig('reasoning_effort', e.target.value)
                  }
                  className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
                >
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-500">
                  thinking_budget_tokens
                </label>
                <input
                  type="number"
                  min={0}
                  max={100000}
                  step={512}
                  value={modelConfig.thinking_budget_tokens}
                  onChange={(e) =>
                    updateModelConfig(
                      'thinking_budget_tokens',
                      parseInt(e.target.value) || 0,
                    )
                  }
                  className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
                />
              </div>
            </div>
          )}
        </div>
      </section>

      {/* -- Input mapping (simple key-value editor) -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">输入字段配置</h3>
        <p className="text-[10px] text-slate-400">
          格式: key = {'{{node_xxx.output.field}}'} (每行一个)
        </p>
        <textarea
          rows={3}
          value={Object.entries(config.input_mapping ?? {})
            .map(([k, v]) => `${k} = ${v}`)
            .join('\n')}
          onChange={(e) => {
            const mapping: Record<string, string> = {};
            e.target.value.split('\n').forEach((line) => {
              const idx = line.indexOf('=');
              if (idx > 0) {
                const key = line.slice(0, idx).trim();
                const val = line.slice(idx + 1).trim();
                if (key) mapping[key] = val;
              }
            });
            onChange({ input_mapping: mapping });
          }}
          placeholder="task = {{node_input.output.user_request}}"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </section>

      {/* -- Output Schema (JSON editor) -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">输出 Schema 配置</h3>
        <textarea
          rows={4}
          value={
            config.output_schema
              ? JSON.stringify(config.output_schema, null, 2)
              : ''
          }
          onChange={(e) => {
            try {
              const parsed = JSON.parse(e.target.value);
              onChange({ output_schema: parsed });
            } catch {
              // Don't update on invalid JSON — user is still typing
            }
          }}
          placeholder='{"type": "object", "properties": {...}}'
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </section>

      {/* -- MCP permissions -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">
          MCP 工具权限
          <UnsupportedBadge supported={capabilities?.tool_calling} />
        </h3>
        <div>
          <label className="block text-slate-500">
            允许调用的 MCP 工具 (逗号分隔)
          </label>
          <input
            type="text"
            value={mcpPerms.allow.join(', ')}
            onChange={(e) =>
              updateMcp(
                'allow',
                e.target.value
                  .split(',')
                  .map((s) => s.trim())
                  .filter(Boolean),
              )
            }
            placeholder="browser.search, http.get"
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          />
        </div>
        <div>
          <label className="block text-slate-500">
            需要确认的工具 (逗号分隔)
          </label>
          <input
            type="text"
            value={mcpPerms.require_confirmation.join(', ')}
            onChange={(e) =>
              updateMcp(
                'require_confirmation',
                e.target.value
                  .split(',')
                  .map((s) => s.trim())
                  .filter(Boolean),
              )
            }
            placeholder="shell.exec, filesystem.write_file"
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          />
        </div>
        <div>
          <label className="block text-slate-500">最大工具调用次数</label>
          <input
            type="number"
            min={0}
            max={100}
            value={mcpPerms.max_tool_calls}
            onChange={(e) =>
              updateMcp('max_tool_calls', parseInt(e.target.value) || 0)
            }
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          />
        </div>
      </section>

      {/* -- Skills -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">启用的 Skill</h3>
        <input
          type="text"
          value={(config.skills ?? []).join(', ')}
          onChange={(e) =>
            onChange({
              skills: e.target.value
                .split(',')
                .map((s) => s.trim())
                .filter(Boolean),
            })
          }
          placeholder="video_script_writing, task_understanding"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
        <p className="text-[10px] text-slate-400">
          Skill 注册表将在 Phase 6 接入，届时改为多选列表
        </p>
      </section>

      {/* -- Execution policy -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">执行策略</h3>
        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="block text-slate-500">节点超时时间 (秒)</label>
            <input
              type="number"
              min={1}
              max={3600}
              value={execution.timeout_seconds}
              onChange={(e) =>
                updateExecution(
                  'timeout_seconds',
                  parseInt(e.target.value) || 300,
                )
              }
              className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-slate-500">失败重试次数</label>
            <input
              type="number"
              min={0}
              max={10}
              value={execution.retry_count}
              onChange={(e) =>
                updateExecution('retry_count', parseInt(e.target.value) || 0)
              }
              className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
            />
          </div>
        </div>
        <div>
          <label className="block text-slate-500">失败处理策略</label>
          <select
            value={execution.on_error}
            onChange={(e) => updateExecution('on_error', e.target.value)}
            className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
          >
            <option value="stop_workflow">stop_workflow (停止工作流)</option>
            <option value="continue">continue (继续执行)</option>
            <option value="skip_downstream">
              skip_downstream (跳过下游)
            </option>
            <option value="retry">retry (按重试次数重试)</option>
          </select>
        </div>
      </section>

      {/* -- Single node test (placeholder) -- */}
      <section className="space-y-2">
        <h3 className="font-semibold text-slate-700">单节点测试</h3>
        <button
          type="button"
          disabled
          title="待执行引擎接入 (Phase 4)"
          className="rounded-md border border-slate-200 px-3 py-1.5 text-xs text-slate-400 opacity-60"
        >
          测试此节点
        </button>
      </section>

      {/* -- Last run info (placeholder) -- */}
      <section className="space-y-1">
        <h3 className="font-semibold text-slate-700">最近运行信息</h3>
        <p className="text-[10px] text-slate-400">
          执行引擎接入后将显示最近一次运行的输入、输出和错误信息。
        </p>
      </section>
    </div>
  );
}
