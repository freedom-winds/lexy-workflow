import { memo } from 'react';
import { Handle, Position, type NodeProps } from 'reactflow';
import { getNodeKindMeta } from './nodeCatalog';

/**
 * Data payload stored on every React Flow node we render.
 *
 * Keep this minimal. Heavier per-kind state (prompt, model config, etc.)
 * lives on the canonical `WorkflowNode` JSON the editor saves to the
 * backend; the canvas only needs enough to draw a meaningful card.
 */
export interface WorkflowNodeData {
  /** Canonical node kind (matches `WorkflowNode.type`). */
  kind: string;
  /** Display name shown on the card header. */
  name: string;
  /** Optional one-line description rendered under the header. */
  description?: string;
  /** Whether the node is enabled. Disabled nodes render dimmed. */
  enabled?: boolean;
}

/**
 * Custom React Flow node renderer used by every node in the canvas.
 *
 * We render a single shared component because the visual treatment is
 * almost identical across the 10 node kinds (label, description, status
 * dot). Per-kind divergence is captured in the catalog accent colors.
 */
function WorkflowNodeCardImpl({ data, selected }: NodeProps<WorkflowNodeData>) {
  const meta = getNodeKindMeta(data.kind);
  const enabled = data.enabled !== false;

  return (
    <div
      className={[
        'min-w-[180px] max-w-[240px] rounded-md border bg-white shadow-sm',
        'text-left transition-shadow',
        selected
          ? 'border-brand shadow-md ring-2 ring-brand/30'
          : 'border-slate-200 hover:shadow-md',
        enabled ? '' : 'opacity-60',
      ].join(' ')}
    >
      {/* Top input handle (single port for now). */}
      <Handle
        type="target"
        position={Position.Top}
        className="!h-2 !w-2 !rounded-full !border-2 !border-white !bg-slate-400"
      />

      <div className="flex items-center gap-2 border-b px-3 py-2">
        <span
          className={`flex h-6 w-6 shrink-0 items-center justify-center rounded text-[10px] font-semibold ${meta.accent}`}
        >
          {meta.icon}
        </span>
        <div className="min-w-0 flex-1">
          <div
            className="truncate text-sm font-semibold text-slate-900"
            title={data.name}
          >
            {data.name || meta.defaultName}
          </div>
          <div className="truncate text-[11px] text-slate-400" title={meta.label}>
            {meta.label}
          </div>
        </div>
        {!enabled && (
          <span
            className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500"
            title="节点已停用"
          >
            停用
          </span>
        )}
      </div>

      {data.description && (
        <p
          className="line-clamp-2 px-3 py-2 text-xs text-slate-600"
          title={data.description}
        >
          {data.description}
        </p>
      )}

      {/* Bottom output handle. */}
      <Handle
        type="source"
        position={Position.Bottom}
        className="!h-2 !w-2 !rounded-full !border-2 !border-white !bg-slate-400"
      />
    </div>
  );
}

export const WorkflowNodeCard = memo(WorkflowNodeCardImpl);

/**
 * Type map passed to React Flow's `nodeTypes` prop.
 *
 * We register a single shared renderer under the key `workflow_node`. The
 * canonical workflow node kind (`agent`, `loop`, ...) is carried in
 * `node.data.kind`, not in `node.type`, so we don't have to register a
 * dozen near-identical components.
 */
export const NODE_TYPE_KEY = 'workflow_node';

export const nodeTypes = {
  [NODE_TYPE_KEY]: WorkflowNodeCard,
};
