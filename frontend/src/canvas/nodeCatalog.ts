/**
 * Workflow node catalog (req.md section 6.2.2).
 *
 * Lists the 10 node kinds the canvas must support. Each entry carries
 * presentation metadata (label, accent color, short description) plus the
 * canonical type string that gets stored in `WorkflowNode.type` and used
 * by the executor.
 */

export type NodeKind =
  | 'input'
  | 'agent'
  | 'skill'
  | 'mcp_tool'
  | 'condition'
  | 'loop'
  | 'transform'
  | 'human_review'
  | 'file_output'
  | 'output';

export interface NodeKindMeta {
  /** Stable type identifier (matches WorkflowNode.type). */
  kind: NodeKind;
  /** Human-friendly label shown in the library and on canvas nodes. */
  label: string;
  /** Two-line summary used in the library tooltip / card. */
  description: string;
  /**
   * Tailwind classes for the small badge / accent strip rendered on each
   * node card. Keep the palette consistent so users can recognise node
   * categories at a glance.
   */
  accent: string;
  /** Short single-character or two-character icon glyph used as a logo. */
  icon: string;
  /** Default name template applied when a node is dropped onto the canvas. */
  defaultName: string;
}

export const NODE_CATALOG: NodeKindMeta[] = [
  {
    kind: 'input',
    label: '输入节点',
    description: '工作流入口，接收用户请求或上游数据。',
    accent: 'bg-sky-100 text-sky-700 border-sky-300',
    icon: 'IN',
    defaultName: '输入',
  },
  {
    kind: 'agent',
    label: 'AI Agent 节点',
    description: '通过 Prompt 调用模型，可启用 Skill / 调用 MCP 工具。',
    accent: 'bg-violet-100 text-violet-700 border-violet-300',
    icon: 'AI',
    defaultName: 'AI Agent',
  },
  {
    kind: 'skill',
    label: 'Skill 节点',
    description: '直接执行内置 Skill 默认 Prompt 与输出 Schema。',
    accent: 'bg-fuchsia-100 text-fuchsia-700 border-fuchsia-300',
    icon: 'SK',
    defaultName: 'Skill',
  },
  {
    kind: 'mcp_tool',
    label: 'MCP 工具节点',
    description: '调用单个 MCP 工具（高风险工具会触发人工确认）。',
    accent: 'bg-amber-100 text-amber-700 border-amber-300',
    icon: 'MC',
    defaultName: 'MCP 工具',
  },
  {
    kind: 'condition',
    label: '条件节点',
    description: '按规则路由到不同下游分支。',
    accent: 'bg-emerald-100 text-emerald-700 border-emerald-300',
    icon: 'IF',
    defaultName: '条件',
  },
  {
    kind: 'loop',
    label: '循环节点',
    description: '对数组型上下文循环执行子流程。',
    accent: 'bg-teal-100 text-teal-700 border-teal-300',
    icon: 'LP',
    defaultName: '循环',
  },
  {
    kind: 'transform',
    label: '数据转换节点',
    description: '使用 JSON 表达式或脚本对上下文做结构化转换。',
    accent: 'bg-cyan-100 text-cyan-700 border-cyan-300',
    icon: 'TR',
    defaultName: '数据转换',
  },
  {
    kind: 'human_review',
    label: '人工确认节点',
    description: '暂停工作流，等待用户批准、编辑或拒绝。',
    accent: 'bg-rose-100 text-rose-700 border-rose-300',
    icon: 'HR',
    defaultName: '人工确认',
  },
  {
    kind: 'file_output',
    label: '文件输出节点',
    description: '将上下文中的字段写入工作目录下的文件。',
    accent: 'bg-orange-100 text-orange-700 border-orange-300',
    icon: 'FO',
    defaultName: '文件输出',
  },
  {
    kind: 'output',
    label: '最终输出节点',
    description: '工作流最终输出，会汇总到 Run 摘要里。',
    accent: 'bg-slate-100 text-slate-700 border-slate-300',
    icon: 'OUT',
    defaultName: '最终输出',
  },
];

const KIND_INDEX: Record<NodeKind, NodeKindMeta> = NODE_CATALOG.reduce(
  (acc, item) => {
    acc[item.kind] = item;
    return acc;
  },
  {} as Record<NodeKind, NodeKindMeta>,
);

/**
 * Look up presentation metadata for a node kind. Returns a generic
 * fallback when an unknown kind is encountered (older workflows or
 * imported JSON might reference types we don't ship by default).
 */
export function getNodeKindMeta(kind: string): NodeKindMeta {
  if (kind in KIND_INDEX) {
    return KIND_INDEX[kind as NodeKind];
  }
  return {
    kind: kind as NodeKind,
    label: kind || '未知节点',
    description: '未注册的节点类型，可能是从外部导入的工作流。',
    accent: 'bg-slate-100 text-slate-600 border-slate-300',
    icon: '?',
    defaultName: kind || '节点',
  };
}

/** Drag-and-drop MIME type used by the node library / canvas drop handlers. */
export const NODE_DRAG_MIME = 'application/x-lexy-node-kind';
