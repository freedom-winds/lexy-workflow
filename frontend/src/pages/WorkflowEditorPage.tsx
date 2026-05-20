import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ReactFlowProvider, type Edge, type Node } from 'reactflow';
import {
  ApiClientError,
  exportWorkflow,
  getWorkflow,
  importWorkflow,
  updateWorkflow,
} from '../api/client';
import { autoLayout } from '../canvas/autoLayout';
import type { WorkflowNode, WorkflowRead } from '../api/types';
import AgentNodeConfigPanel, {
  type AgentNodeConfig,
} from '../canvas/AgentNodeConfigPanel';
import GenericNodeConfigPanel from '../canvas/GenericNodeConfigPanel';
import NodeLibrary from '../canvas/NodeLibrary';
import WorkflowCanvas, {
  type WorkflowCanvasHandle,
} from '../canvas/WorkflowCanvas';
import { NODE_TYPE_KEY, type WorkflowNodeData } from '../canvas/WorkflowNodeCard';
import { getNodeKindMeta } from '../canvas/nodeCatalog';

/**
 * Workflow editor page (req.md section 6.2).
 *
 * Layout:
 *   top:    save / run / debug / import / export action bar
 *   left:   node library (Phase 3.2 step 1)
 *   center: React Flow canvas (Phase 3.2 step 1)
 *   right:  node config panel placeholder (filled by Phase 3.3)
 *   bottom: run log dock placeholder (filled by Phase 3.3)
 *
 * Subsequent steps will replace the placeholders. This file owns the
 * canonical workflow state (`WorkflowRead`) and handles save / load
 * against the backend.
 */

/**
 * Bridge from canonical `WorkflowNode` JSON (backend) to a React Flow
 * `Node<WorkflowNodeData>`. Position falls back to a deterministic grid
 * so legacy workflows without saved positions still render usefully.
 */
function toFlowNode(
  node: WorkflowNode,
  index: number,
): Node<WorkflowNodeData> {
  const pos = node.position ?? {
    x: 80 + (index % 4) * 240,
    y: 80 + Math.floor(index / 4) * 160,
  };
  return {
    id: node.id,
    type: NODE_TYPE_KEY,
    position: { x: pos.x ?? 0, y: pos.y ?? 0 },
    data: {
      kind: node.type,
      name: (node.name as string) || getNodeKindMeta(node.type).defaultName,
      description: (node.description as string) || undefined,
      enabled: node.enabled !== false,
    },
  };
}

/** Bridge from React Flow node back to canonical workflow JSON. */
function fromFlowNode(
  node: Node<WorkflowNodeData>,
  extraConfig?: Record<string, unknown>,
): WorkflowNode {
  return {
    id: node.id,
    type: node.data.kind,
    name: node.data.name,
    description: node.data.description ?? '',
    enabled: node.data.enabled !== false,
    position: { x: node.position.x, y: node.position.y },
    ...(extraConfig ?? {}),
  };
}

function toFlowEdge(edge: {
  id: string;
  source: string;
  target: string;
  source_handle?: string | null;
  target_handle?: string | null;
}): Edge {
  return {
    id: edge.id,
    source: edge.source,
    target: edge.target,
    sourceHandle: edge.source_handle ?? undefined,
    targetHandle: edge.target_handle ?? undefined,
    type: 'smoothstep',
  };
}

function fromFlowEdge(edge: Edge) {
  return {
    id: edge.id,
    source: edge.source,
    target: edge.target,
    source_handle: edge.sourceHandle ?? null,
    target_handle: edge.targetHandle ?? null,
  };
}

export default function WorkflowEditorPage() {
  const { workflowId } = useParams<{ workflowId: string }>();
  const navigate = useNavigate();

  const [workflow, setWorkflow] = useState<WorkflowRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [flowNodes, setFlowNodes] = useState<Node<WorkflowNodeData>[]>([]);
  const [flowEdges, setFlowEdges] = useState<Edge[]>([]);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  /**
   * Node config store: maps node id → extra config fields (prompt,
   * model_config, skills, mcp_permissions, execution, input_mapping,
   * output_schema). These are persisted as part of the WorkflowNode JSON
   * but are NOT stored in the React Flow node data (which only has display
   * fields). On save, we merge these back into the canonical nodes.
   */
  const [nodeConfigs, setNodeConfigs] = useState<
    Record<string, Record<string, unknown>>
  >({});

  // Imperative handle to the canvas (delete / duplicate from the side panel).
  const canvasRef = useRef<WorkflowCanvasHandle | null>(null);

  // Load workflow on mount.
  useEffect(() => {
    if (!workflowId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    getWorkflow(workflowId)
      .then((wf) => {
        if (cancelled) return;
        setWorkflow(wf);
        setFlowNodes(wf.nodes.map((n, i) => toFlowNode(n, i)));
        setFlowEdges(wf.edges.map((e) => toFlowEdge(e as any)));
        // Extract extra config fields from each node into nodeConfigs
        const configs: Record<string, Record<string, unknown>> = {};
        for (const n of wf.nodes) {
          const { id, type, name, description, enabled, position, ...extra } = n;
          if (Object.keys(extra).length > 0) {
            configs[id] = extra;
          }
        }
        setNodeConfigs(configs);
        setDirty(false);
      })
      .catch((err) => {
        if (cancelled) return;
        const msg =
          err instanceof ApiClientError
            ? err.detail
            : err instanceof Error
              ? err.message
              : '加载工作流失败';
        setError(msg);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [workflowId]);

  const handleCanvasChange = useCallback(
    (nodes: Node<WorkflowNodeData>[], edges: Edge[]) => {
      setFlowNodes(nodes);
      setFlowEdges(edges);
      setDirty(true);
    },
    [],
  );

  const handleSave = useCallback(async () => {
    if (!workflow || !workflowId || saving) return;
    setSaving(true);
    setSaveError(null);
    try {
      const updated = await updateWorkflow(workflowId, {
        nodes: flowNodes.map((n) => fromFlowNode(n, nodeConfigs[n.id])),
        edges: flowEdges.map(fromFlowEdge),
      });
      setWorkflow(updated);
      setDirty(false);
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.detail
          : err instanceof Error
            ? err.message
            : '保存失败';
      setSaveError(msg);
    } finally {
      setSaving(false);
    }
  }, [workflow, workflowId, flowNodes, flowEdges, nodeConfigs, saving]);

  const selectedNode = useMemo(
    () => flowNodes.find((n) => n.id === selectedNodeId) ?? null,
    [flowNodes, selectedNodeId],
  );

  const selectedKindMeta = selectedNode
    ? getNodeKindMeta(selectedNode.data.kind)
    : null;

  if (!workflowId) {
    return (
      <div className="p-8 text-sm text-slate-500">未指定工作流 ID。</div>
    );
  }

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-slate-500">
        加载中…
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 p-8 text-center">
        <p className="text-sm text-rose-600">{error}</p>
        <Link
          to="/"
          className="rounded-md border px-3 py-1.5 text-sm hover:bg-slate-50"
        >
          返回首页
        </Link>
      </div>
    );
  }

  if (!workflow) return null;

  return (
    <div className="flex h-full flex-col">
      {/* Top action bar (req.md 6.2 layout). */}
      <div className="flex items-center justify-between border-b bg-white px-4 py-2">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="rounded-md border px-2 py-1 text-xs text-slate-600 hover:bg-slate-50"
          >
            ← 返回
          </button>
          <div className="min-w-0">
            <h1 className="truncate text-sm font-semibold text-slate-900">
              {workflow.name}
            </h1>
            <p className="truncate text-[11px] text-slate-400">
              ID: {workflow.id} · v{workflow.version}
              {dirty && (
                <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-700">
                  未保存
                </span>
              )}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {saveError && (
            <span className="text-xs text-rose-600">{saveError}</span>
          )}
          <button
            type="button"
            onClick={() => {
              const laid = autoLayout(flowNodes, flowEdges);
              setFlowNodes(laid);
              setDirty(true);
            }}
            disabled={flowNodes.length === 0}
            className="rounded-md border px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50 disabled:opacity-50"
            title="自动布局 (dagre top-to-bottom)"
          >
            自动布局
          </button>
          <button
            type="button"
            onClick={() => {
              const input = document.createElement('input');
              input.type = 'file';
              input.accept = '.json,application/json';
              input.onchange = async () => {
                const file = input.files?.[0];
                if (!file) return;
                try {
                  const text = await file.text();
                  const json = JSON.parse(text);
                  const created = await importWorkflow(json);
                  navigate(`/workflows/${created.id}`);
                } catch (err) {
                  const msg =
                    err instanceof ApiClientError
                      ? err.detail
                      : '导入失败：JSON 格式错误或验证不通过';
                  setSaveError(msg);
                }
              };
              input.click();
            }}
            className="rounded-md border px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50"
          >
            导入
          </button>
          <button
            type="button"
            onClick={async () => {
              if (!workflowId) return;
              try {
                const data = await exportWorkflow(workflowId);
                const blob = new Blob([JSON.stringify(data, null, 2)], {
                  type: 'application/json',
                });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `${workflow?.name ?? 'workflow'}.json`;
                a.click();
                URL.revokeObjectURL(url);
              } catch {
                // silent fail — could add toast later
              }
            }}
            className="rounded-md border px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50"
          >
            导出
          </button>
          <button
            type="button"
            disabled
            title="待执行引擎接入"
            className="rounded-md border px-2.5 py-1 text-xs text-slate-400 opacity-60"
          >
            调试
          </button>
          <button
            type="button"
            disabled
            title="待执行引擎接入"
            className="rounded-md border px-2.5 py-1 text-xs text-slate-400 opacity-60"
          >
            运行
          </button>
          <button
            type="button"
            onClick={handleSave}
            disabled={!dirty || saving}
            className="rounded-md bg-brand px-3 py-1 text-xs font-medium text-white hover:bg-brand-dark disabled:opacity-50"
          >
            {saving ? '保存中…' : '保存'}
          </button>
        </div>
      </div>

      {/* Main editor body: left library, center canvas, right config. */}
      <div className="flex flex-1 overflow-hidden">
        <NodeLibrary />
        <div className="flex flex-1 flex-col overflow-hidden">
          <div className="relative flex-1 overflow-hidden">
            <ReactFlowProvider>
              <WorkflowCanvas
                ref={canvasRef}
                initialNodes={flowNodes}
                initialEdges={flowEdges}
                onChange={handleCanvasChange}
                onNodeSelect={setSelectedNodeId}
              />
            </ReactFlowProvider>
          </div>
          {/* Bottom run log dock placeholder. */}
          <div className="h-32 shrink-0 overflow-y-auto border-t bg-white px-4 py-2 text-xs text-slate-500">
            <div className="mb-1 flex items-center justify-between">
              <span className="font-semibold text-slate-700">运行日志</span>
              <span className="text-slate-400">
                节点 {flowNodes.length} · 连线 {flowEdges.length}
              </span>
            </div>
            <p className="text-slate-400">
              执行引擎接入后会在这里实时展示节点状态、模型请求 / 响应、工具调用与错误信息。
            </p>
          </div>
        </div>
        {/* Right config panel placeholder. */}
        <aside className="flex h-full w-80 shrink-0 flex-col border-l bg-white">
          <div className="border-b px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">节点配置</h2>
            <p className="mt-0.5 text-[11px] text-slate-500">
              选中画布节点后在此编辑
            </p>
          </div>
          <div className="flex-1 overflow-y-auto p-4">
            {selectedNode && selectedKindMeta ? (
              <div className="space-y-3">
                {/* Type badge + action buttons (shared across all node kinds) */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span
                      className={`flex h-5 w-5 items-center justify-center rounded text-[10px] font-semibold ${selectedKindMeta.accent}`}
                    >
                      {selectedKindMeta.icon}
                    </span>
                    <span className="text-xs font-medium text-slate-800">
                      {selectedKindMeta.label}
                    </span>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() =>
                        canvasRef.current?.duplicateNode(selectedNode.id)
                      }
                      className="rounded border border-slate-200 px-1.5 py-0.5 text-[10px] text-slate-600 hover:bg-slate-50"
                      title="Ctrl+D"
                    >
                      复制
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        canvasRef.current?.deleteNode(selectedNode.id)
                      }
                      className="rounded border border-rose-200 bg-rose-50 px-1.5 py-0.5 text-[10px] text-rose-700 hover:bg-rose-100"
                      title="Delete"
                    >
                      删除
                    </button>
                  </div>
                </div>

                {/* Agent node: full config panel */}
                {selectedNode.data.kind === 'agent' ? (
                  <AgentNodeConfigPanel
                    nodeId={selectedNode.id}
                    config={{
                      name: selectedNode.data.name,
                      description: selectedNode.data.description,
                      enabled: selectedNode.data.enabled,
                      ...(nodeConfigs[selectedNode.id] as AgentNodeConfig),
                    }}
                    onChange={(patch) => {
                      const nodeId = selectedNode.id;
                      // Update display fields on the canvas node
                      if (
                        'name' in patch ||
                        'description' in patch ||
                        'enabled' in patch
                      ) {
                        setFlowNodes((nds) =>
                          nds.map((n) =>
                            n.id === nodeId
                              ? {
                                  ...n,
                                  data: {
                                    ...n.data,
                                    ...(patch.name !== undefined && {
                                      name: patch.name,
                                    }),
                                    ...(patch.description !== undefined && {
                                      description: patch.description,
                                    }),
                                    ...(patch.enabled !== undefined && {
                                      enabled: patch.enabled,
                                    }),
                                  },
                                }
                              : n,
                          ),
                        );
                      }
                      // Update extra config fields in nodeConfigs store
                      const {
                        name: _n,
                        description: _d,
                        enabled: _e,
                        ...extraPatch
                      } = patch;
                      if (Object.keys(extraPatch).length > 0) {
                        setNodeConfigs((prev) => ({
                          ...prev,
                          [nodeId]: {
                            ...(prev[nodeId] ?? {}),
                            ...extraPatch,
                          },
                        }));
                      }
                      setDirty(true);
                    }}
                  />
                ) : (
                  <GenericNodeConfigPanel
                    nodeId={selectedNode.id}
                    kind={selectedNode.data.kind}
                    config={{
                      name: selectedNode.data.name,
                      description: selectedNode.data.description,
                      enabled: selectedNode.data.enabled,
                      ...(nodeConfigs[selectedNode.id] ?? {}),
                    }}
                    onChange={(patch) => {
                      const nodeId = selectedNode.id;
                      if (
                        'name' in patch ||
                        'description' in patch ||
                        'enabled' in patch
                      ) {
                        setFlowNodes((nds) =>
                          nds.map((n) =>
                            n.id === nodeId
                              ? {
                                  ...n,
                                  data: {
                                    ...n.data,
                                    ...(patch.name !== undefined && {
                                      name: patch.name,
                                    }),
                                    ...(patch.description !== undefined && {
                                      description: patch.description,
                                    }),
                                    ...(patch.enabled !== undefined && {
                                      enabled: patch.enabled,
                                    }),
                                  },
                                }
                              : n,
                          ),
                        );
                      }
                      const {
                        name: _n,
                        description: _d,
                        enabled: _e,
                        ...extraPatch
                      } = patch;
                      if (Object.keys(extraPatch).length > 0) {
                        setNodeConfigs((prev) => ({
                          ...prev,
                          [nodeId]: {
                            ...(prev[nodeId] ?? {}),
                            ...extraPatch,
                          },
                        }));
                      }
                      setDirty(true);
                    }}
                  />
                )}
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                未选中节点。从左侧拖入或点击画布上的节点。提示：选中节点后可按
                Delete 删除，按 Ctrl+D 复制。
              </p>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
