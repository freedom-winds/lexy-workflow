/**
 * Generic node configuration panel for all non-agent node types.
 *
 * Covers: input, skill, mcp_tool, condition, loop, transform,
 * human_review, file_output, output.
 *
 * Each type shows name/description/enabled plus type-specific fields.
 */
import type { NodeKind } from './nodeCatalog';

export interface GenericNodeConfig {
  name?: string;
  description?: string;
  enabled?: boolean;
  // Type-specific extra fields (stored as arbitrary JSON on the node)
  [key: string]: unknown;
}

interface GenericNodeConfigPanelProps {
  nodeId: string;
  kind: NodeKind | string;
  config: GenericNodeConfig;
  onChange: (patch: Partial<GenericNodeConfig>) => void;
}

export default function GenericNodeConfigPanel({
  nodeId,
  kind,
  config,
  onChange,
}: GenericNodeConfigPanelProps) {
  return (
    <div className="space-y-4 text-xs">
      {/* -- Basic info (shared) -- */}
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
            checked={config.enabled !== false}
            onChange={(e) => onChange({ enabled: e.target.checked })}
            className="h-3.5 w-3.5 rounded border-slate-300"
          />
          <label className="text-slate-600">启用状态</label>
        </div>
      </section>

      {/* -- Type-specific sections -- */}
      {kind === 'input' && <InputNodeFields config={config} onChange={onChange} />}
      {kind === 'skill' && <SkillNodeFields config={config} onChange={onChange} />}
      {kind === 'mcp_tool' && <McpToolNodeFields config={config} onChange={onChange} />}
      {kind === 'condition' && <ConditionNodeFields config={config} onChange={onChange} />}
      {kind === 'loop' && <LoopNodeFields config={config} onChange={onChange} />}
      {kind === 'transform' && <TransformNodeFields config={config} onChange={onChange} />}
      {kind === 'human_review' && <HumanReviewNodeFields config={config} onChange={onChange} />}
      {kind === 'file_output' && <FileOutputNodeFields config={config} onChange={onChange} />}
      {kind === 'output' && <OutputNodeFields config={config} onChange={onChange} />}
    </div>
  );
}

// ---------- Type-specific field components ----------

interface FieldProps {
  config: GenericNodeConfig;
  onChange: (patch: Partial<GenericNodeConfig>) => void;
}

function InputNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">输入配置</h3>
      <div>
        <label className="block text-slate-500">输出 Schema (JSON)</label>
        <textarea
          rows={4}
          value={
            config.output_schema
              ? JSON.stringify(config.output_schema, null, 2)
              : ''
          }
          onChange={(e) => {
            try {
              onChange({ output_schema: JSON.parse(e.target.value) });
            } catch { /* user typing */ }
          }}
          placeholder='{"type": "object", "properties": {"user_request": {"type": "string"}}}'
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
      <p className="text-[10px] text-slate-400">
        输入节点定义工作流入口数据结构，运行时由用户提供。
      </p>
    </section>
  );
}

function SkillNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">Skill 配置</h3>
      <div>
        <label className="block text-slate-500">Skill ID</label>
        <input
          type="text"
          value={(config.skill_id as string) ?? ''}
          onChange={(e) => onChange({ skill_id: e.target.value })}
          placeholder="video_script_writing"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
      </div>
      <div>
        <label className="block text-slate-500">覆盖 Prompt (可选)</label>
        <textarea
          rows={2}
          value={(config.override_prompt as string) ?? ''}
          onChange={(e) => onChange({ override_prompt: e.target.value })}
          placeholder="留空则使用 Skill 默认 Prompt"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
      </div>
      <p className="text-[10px] text-slate-400">
        Skill 节点直接执行内置 Skill 的默认 Prompt 与输出 Schema。
      </p>
    </section>
  );
}

function McpToolNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">MCP 工具配置</h3>
      <div>
        <label className="block text-slate-500">工具 ID</label>
        <input
          type="text"
          value={(config.tool_id as string) ?? ''}
          onChange={(e) => onChange({ tool_id: e.target.value })}
          placeholder="browser.search"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
      </div>
      <div>
        <label className="block text-slate-500">输入参数 (JSON)</label>
        <textarea
          rows={3}
          value={
            config.tool_input
              ? JSON.stringify(config.tool_input, null, 2)
              : ''
          }
          onChange={(e) => {
            try {
              onChange({ tool_input: JSON.parse(e.target.value) });
            } catch { /* user typing */ }
          }}
          placeholder='{"query": "{{node_input.output.user_request}}"}'
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
      <div className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={(config.require_confirmation as boolean) ?? false}
          onChange={(e) => onChange({ require_confirmation: e.target.checked })}
          className="h-3.5 w-3.5 rounded border-slate-300"
        />
        <label className="text-slate-600">需要人工确认</label>
      </div>
    </section>
  );
}

function ConditionNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">条件配置</h3>
      <div>
        <label className="block text-slate-500">条件表达式</label>
        <textarea
          rows={2}
          value={(config.condition_expr as string) ?? ''}
          onChange={(e) => onChange({ condition_expr: e.target.value })}
          placeholder="{{prev.output.score}} > 0.8"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
      <div>
        <label className="block text-slate-500">True 分支目标节点 ID</label>
        <input
          type="text"
          value={(config.true_target as string) ?? ''}
          onChange={(e) => onChange({ true_target: e.target.value })}
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
      </div>
      <div>
        <label className="block text-slate-500">False 分支目标节点 ID</label>
        <input
          type="text"
          value={(config.false_target as string) ?? ''}
          onChange={(e) => onChange({ false_target: e.target.value })}
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
      </div>
    </section>
  );
}

function LoopNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">循环配置</h3>
      <div>
        <label className="block text-slate-500">循环对象表达式</label>
        <input
          type="text"
          value={(config.loop_over as string) ?? ''}
          onChange={(e) => onChange({ loop_over: e.target.value })}
          placeholder="{{node_image_prompt.output.image_prompts}}"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
      <div>
        <label className="block text-slate-500">每次循环调用工具 (逗号分隔)</label>
        <input
          type="text"
          value={
            Array.isArray(config.loop_tools)
              ? (config.loop_tools as string[]).join(', ')
              : ''
          }
          onChange={(e) =>
            onChange({
              loop_tools: e.target.value
                .split(',')
                .map((s) => s.trim())
                .filter(Boolean),
            })
          }
          placeholder="image.generate, filesystem.write_file"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
      </div>
      <div>
        <label className="block text-slate-500">最大循环次数</label>
        <input
          type="number"
          min={1}
          max={1000}
          value={(config.max_iterations as number) ?? 50}
          onChange={(e) =>
            onChange({ max_iterations: parseInt(e.target.value) || 50 })
          }
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
      </div>
    </section>
  );
}

function TransformNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">数据转换配置</h3>
      <div>
        <label className="block text-slate-500">转换表达式 / 脚本</label>
        <textarea
          rows={4}
          value={(config.transform_expr as string) ?? ''}
          onChange={(e) => onChange({ transform_expr: e.target.value })}
          placeholder="JSON 表达式或 Python 脚本"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
      <div>
        <label className="block text-slate-500">输出 Schema (JSON)</label>
        <textarea
          rows={3}
          value={
            config.output_schema
              ? JSON.stringify(config.output_schema, null, 2)
              : ''
          }
          onChange={(e) => {
            try {
              onChange({ output_schema: JSON.parse(e.target.value) });
            } catch { /* user typing */ }
          }}
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
    </section>
  );
}

function HumanReviewNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">人工确认配置</h3>
      <div>
        <label className="block text-slate-500">提示信息</label>
        <textarea
          rows={2}
          value={(config.review_prompt as string) ?? ''}
          onChange={(e) => onChange({ review_prompt: e.target.value })}
          placeholder="请审核以下内容，确认后继续…"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-sm focus:border-brand focus:outline-none"
        />
      </div>
      <div className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={(config.allow_edit as boolean) ?? true}
          onChange={(e) => onChange({ allow_edit: e.target.checked })}
          className="h-3.5 w-3.5 rounded border-slate-300"
        />
        <label className="text-slate-600">允许用户编辑内容</label>
      </div>
      <p className="text-[10px] text-slate-400">
        运行到此节点时暂停，等待用户批准、编辑或拒绝。
      </p>
    </section>
  );
}

function FileOutputNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">文件输出配置</h3>
      <div>
        <label className="block text-slate-500">输出路径模板</label>
        <input
          type="text"
          value={(config.output_path as string) ?? ''}
          onChange={(e) => onChange({ output_path: e.target.value })}
          placeholder="output/{{run_id}}/result.json"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
      <div>
        <label className="block text-slate-500">写入内容来源</label>
        <input
          type="text"
          value={(config.content_source as string) ?? ''}
          onChange={(e) => onChange({ content_source: e.target.value })}
          placeholder="{{node_script_writer.output}}"
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
      <p className="text-[10px] text-slate-400">
        文件写入限制在 workspace_dir 内。
      </p>
    </section>
  );
}

function OutputNodeFields({ config, onChange }: FieldProps) {
  return (
    <section className="space-y-2">
      <h3 className="font-semibold text-slate-700">最终输出配置</h3>
      <div>
        <label className="block text-slate-500">输出字段映射 (每行一个: key = 表达式)</label>
        <textarea
          rows={4}
          value={(config.output_fields_raw as string) ?? ''}
          onChange={(e) => onChange({ output_fields_raw: e.target.value })}
          placeholder={`video_path = {{node_video_export.output.video_path}}\nscript = {{node_script_writer.output}}`}
          className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 font-mono text-[11px] focus:border-brand focus:outline-none"
        />
      </div>
      <p className="text-[10px] text-slate-400">
        最终输出节点汇总工作流结果到 Run 摘要。
      </p>
    </section>
  );
}
