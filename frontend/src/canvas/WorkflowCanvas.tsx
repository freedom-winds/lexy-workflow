import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useState,
  type DragEvent,
} from 'react';
// (Note: window.KeyboardEvent is used directly in the keydown handler.)
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  addEdge,
  type Connection,
  type Edge,
  type Node,
  type OnConnect,
  type ReactFlowInstance,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { nodeTypes, NODE_TYPE_KEY, type WorkflowNodeData } from './WorkflowNodeCard';
import { getNodeKindMeta, NODE_DRAG_MIME, type NodeKind } from './nodeCatalog';

interface WorkflowCanvasProps {
  /** Initial nodes (from backend WorkflowRead.nodes). */
  initialNodes?: Node<WorkflowNodeData>[];
  /** Initial edges (from backend WorkflowRead.edges). */
  initialEdges?: Edge[];
  /** Callback fired whenever nodes or edges change (for auto-save). */
  onChange?: (nodes: Node<WorkflowNodeData>[], edges: Edge[]) => void;
  /** Callback fired when a node is selected (opens config panel). */
  onNodeSelect?: (nodeId: string | null) => void;
}

/**
 * Imperative handle exposed to parent components (e.g. the editor page).
 *
 * The right-side config panel calls these to delete or duplicate the
 * currently selected node without having to mirror canvas state.
 */
export interface WorkflowCanvasHandle {
  /** Delete a single node by id (and any connected edges). */
  deleteNode: (id: string) => void;
  /** Duplicate a single node by id (offset by +24,+24, fresh id). */
  duplicateNode: (id: string) => void;
}

function makeNodeId(): string {
  return `node_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
}

/**
 * React Flow canvas (req.md section 6.2.1 items 1-6).
 *
 * Renders the visual workflow editor with:
 *   - drag-and-drop node placement (item 1)
 *   - edge connections (item 2)
 *   - move via React Flow default behaviour (item 6)
 *   - delete via Delete/Backspace + overlay button + imperative API (items 3-4)
 *   - duplicate via Ctrl+D + overlay button + imperative API (item 5)
 *   - zoom / pan / minimap (Phase 3.2 step 3)
 */
const WorkflowCanvas = forwardRef<WorkflowCanvasHandle, WorkflowCanvasProps>(
  function WorkflowCanvas(
    { initialNodes = [], initialEdges = [], onChange, onNodeSelect },
    ref,
  ) {
    const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
    const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);
    const [selectedNodeIds, setSelectedNodeIds] = useState<string[]>([]);
    const [selectedEdgeIds, setSelectedEdgeIds] = useState<string[]>([]);
    const [reactFlowInstance, setReactFlowInstance] =
      useState<ReactFlowInstance | null>(null);

    // -- change propagation ------------------------------------------------
    // Notify parent whenever nodes or edges change (for the dirty flag /
    // auto-save).  We defer to the next tick so React Flow's internal state
    // has a chance to settle before we read it back.
    const handleNodesChange = useCallback(
      (changes: Parameters<typeof onNodesChange>[0]) => {
        onNodesChange(changes);
        setTimeout(() => {
          setNodes((current) => {
            onChange?.(current, edges);
            return current;
          });
        }, 0);
      },
      [onNodesChange, setNodes, edges, onChange],
    );

    const handleEdgesChange = useCallback(
      (changes: Parameters<typeof onEdgesChange>[0]) => {
        onEdgesChange(changes);
        setTimeout(() => {
          setEdges((current) => {
            onChange?.(nodes, current);
            return current;
          });
        }, 0);
      },
      [onEdgesChange, setEdges, nodes, onChange],
    );

    // -- connect -----------------------------------------------------------
    const onConnect: OnConnect = useCallback(
      (connection: Connection) => {
        setEdges((eds) => {
          const updated = addEdge(connection, eds);
          onChange?.(nodes, updated);
          return updated;
        });
      },
      [setEdges, nodes, onChange],
    );

    // -- selection ---------------------------------------------------------
    const handleSelectionChange = useCallback(
      ({
        nodes: selNodes,
        edges: selEdges,
      }: {
        nodes: Node<WorkflowNodeData>[];
        edges: Edge[];
      }) => {
        const nodeIds = selNodes.map((n) => n.id);
        const edgeIds = selEdges.map((e) => e.id);
        setSelectedNodeIds(nodeIds);
        setSelectedEdgeIds(edgeIds);
        onNodeSelect?.(nodeIds.length === 1 ? nodeIds[0] : null);
      },
      [onNodeSelect],
    );

    // -- delete ------------------------------------------------------------
    const deleteNodeIds = useCallback(
      (ids: string[]) => {
        if (ids.length === 0) return;
        const idSet = new Set(ids);
        setNodes((nds) => {
          const updatedNodes = nds.filter((n) => !idSet.has(n.id));
          setEdges((eds) => {
            const updatedEdges = eds.filter(
              (e) => !idSet.has(e.source) && !idSet.has(e.target),
            );
            onChange?.(updatedNodes, updatedEdges);
            return updatedEdges;
          });
          return updatedNodes;
        });
        // Clear selection so toolbar disappears.
        setSelectedNodeIds([]);
      },
      [setNodes, setEdges, onChange],
    );

    const deleteEdgeIds = useCallback(
      (ids: string[]) => {
        if (ids.length === 0) return;
        const idSet = new Set(ids);
        setEdges((eds) => {
          const updated = eds.filter((e) => !idSet.has(e.id));
          onChange?.(nodes, updated);
          return updated;
        });
        setSelectedEdgeIds([]);
      },
      [setEdges, nodes, onChange],
    );

    const handleDeleteSelected = useCallback(() => {
      if (selectedNodeIds.length > 0) {
        deleteNodeIds(selectedNodeIds);
      } else if (selectedEdgeIds.length > 0) {
        deleteEdgeIds(selectedEdgeIds);
      }
    }, [selectedNodeIds, selectedEdgeIds, deleteNodeIds, deleteEdgeIds]);

    // -- duplicate ---------------------------------------------------------
    const duplicateNodeById = useCallback(
      (id: string) => {
        setNodes((nds) => {
          const original = nds.find((n) => n.id === id);
          if (!original) return nds;
          const clone: Node<WorkflowNodeData> = {
            ...original,
            id: makeNodeId(),
            position: {
              x: original.position.x + 24,
              y: original.position.y + 24,
            },
            data: {
              ...original.data,
              name: `${original.data.name} 副本`,
            },
            selected: false,
          };
          const updated = nds.concat(clone);
          onChange?.(updated, edges);
          return updated;
        });
      },
      [setNodes, edges, onChange],
    );

    const handleDuplicateSelected = useCallback(() => {
      if (selectedNodeIds.length === 0) return;
      // Duplicate the first selected node only; multi-select duplicate can
      // come later if users ask for it.
      duplicateNodeById(selectedNodeIds[0]);
    }, [selectedNodeIds, duplicateNodeById]);

    // -- imperative handle for parent (right panel delete button, etc.) ----
    useImperativeHandle(
      ref,
      () => ({
        deleteNode: (id: string) => deleteNodeIds([id]),
        duplicateNode: (id: string) => duplicateNodeById(id),
      }),
      [deleteNodeIds, duplicateNodeById],
    );

    // -- keyboard shortcut: Ctrl+D / Cmd+D = duplicate selected node -------
    useEffect(() => {
      function handler(event: globalThis.KeyboardEvent) {
        const target = event.target as HTMLElement | null;
        // Ignore when the user is typing in an input / textarea / editable.
        if (target) {
          const tag = target.tagName;
          if (
            tag === 'INPUT' ||
            tag === 'TEXTAREA' ||
            tag === 'SELECT' ||
            target.isContentEditable
          ) {
            return;
          }
        }
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'd') {
          if (selectedNodeIds.length > 0) {
            event.preventDefault();
            duplicateNodeById(selectedNodeIds[0]);
          }
        }
      }
      window.addEventListener('keydown', handler);
      return () => window.removeEventListener('keydown', handler);
    }, [selectedNodeIds, duplicateNodeById]);

    // -- drag-and-drop from node library -----------------------------------
    const onDragOver = useCallback((event: DragEvent<HTMLDivElement>) => {
      event.preventDefault();
      event.dataTransfer.dropEffect = 'copy';
    }, []);

    const onDrop = useCallback(
      (event: DragEvent<HTMLDivElement>) => {
        event.preventDefault();
        if (!reactFlowInstance) return;

        const kind =
          event.dataTransfer.getData(NODE_DRAG_MIME) ||
          event.dataTransfer.getData('text/plain');
        if (!kind) return;

        const meta = getNodeKindMeta(kind as NodeKind);
        const position = reactFlowInstance.screenToFlowPosition({
          x: event.clientX,
          y: event.clientY,
        });

        const newNode: Node<WorkflowNodeData> = {
          id: makeNodeId(),
          type: NODE_TYPE_KEY,
          position,
          data: {
            kind,
            name: meta.defaultName,
            enabled: true,
          },
        };

        setNodes((nds) => {
          const updated = nds.concat(newNode);
          onChange?.(updated, edges);
          return updated;
        });
      },
      [reactFlowInstance, setNodes, edges, onChange],
    );

    // Hooks fired by React Flow on its own (e.g. when a user presses the
    // built-in delete key) — we still want the parent to learn about them.
    const handleNodesDelete = useCallback(
      (deleted: Node<WorkflowNodeData>[]) => {
        const idSet = new Set(deleted.map((n) => n.id));
        // React Flow has already removed the nodes; we only need to drop
        // dangling edges and notify the parent.
        setEdges((eds) => {
          const updated = eds.filter(
            (e) => !idSet.has(e.source) && !idSet.has(e.target),
          );
          // Re-read latest nodes inside another setNodes callback to avoid stale closure.
          setNodes((current) => {
            onChange?.(current, updated);
            return current;
          });
          return updated;
        });
        setSelectedNodeIds((ids) => ids.filter((id) => !idSet.has(id)));
      },
      [setEdges, setNodes, onChange],
    );

    const handleEdgesDelete = useCallback(
      (deleted: Edge[]) => {
        const idSet = new Set(deleted.map((e) => e.id));
        setNodes((current) => {
          setEdges((latest) => {
            onChange?.(current, latest);
            return latest;
          });
          return current;
        });
        setSelectedEdgeIds((ids) => ids.filter((id) => !idSet.has(id)));
      },
      [setNodes, setEdges, onChange],
    );

    const showToolbar =
      selectedNodeIds.length > 0 || selectedEdgeIds.length > 0;

    return (
      <div className="relative h-full w-full bg-slate-50">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={handleNodesChange}
          onEdgesChange={handleEdgesChange}
          onConnect={onConnect}
          onSelectionChange={handleSelectionChange}
          onNodesDelete={handleNodesDelete}
          onEdgesDelete={handleEdgesDelete}
          onInit={setReactFlowInstance}
          onDragOver={onDragOver}
          onDrop={onDrop}
          nodeTypes={nodeTypes}
          deleteKeyCode={['Delete', 'Backspace']}
          fitView
          minZoom={0.2}
          maxZoom={2}
          defaultEdgeOptions={{
            type: 'smoothstep',
            animated: false,
            style: { stroke: '#94a3b8', strokeWidth: 2 },
          }}
        >
          <Background color="#cbd5e1" gap={16} />
          <Controls className="rounded-md border border-slate-200 bg-white shadow-sm" />
          <MiniMap
            className="rounded-md border border-slate-200 bg-white shadow-sm"
            nodeColor={(node) => {
              const meta = getNodeKindMeta(node.data.kind);
              const colorMap: Record<string, string> = {
                'bg-sky-100': '#e0f2fe',
                'bg-violet-100': '#ede9fe',
                'bg-fuchsia-100': '#fae8ff',
                'bg-amber-100': '#fef3c7',
                'bg-emerald-100': '#d1fae5',
                'bg-teal-100': '#ccfbf1',
                'bg-cyan-100': '#cffafe',
                'bg-rose-100': '#ffe4e6',
                'bg-orange-100': '#ffedd5',
                'bg-slate-100': '#f1f5f9',
              };
              const bgClass = meta.accent
                .split(' ')
                .find((c) => c.startsWith('bg-'));
              return bgClass && bgClass in colorMap
                ? colorMap[bgClass]
                : '#f1f5f9';
            }}
          />
        </ReactFlow>

        {/* Overlay action toolbar (visible only when something is selected). */}
        {showToolbar && (
          <div
            className="pointer-events-auto absolute right-3 top-3 z-10 flex items-center gap-2 rounded-md border border-slate-200 bg-white px-2 py-1 shadow-md"
            data-testid="canvas-toolbar"
          >
            <span className="px-1 text-[11px] text-slate-500">
              {selectedNodeIds.length > 0
                ? `已选 ${selectedNodeIds.length} 个节点`
                : `已选 ${selectedEdgeIds.length} 条连线`}
            </span>
            {selectedNodeIds.length === 1 && (
              <button
                type="button"
                onClick={handleDuplicateSelected}
                className="rounded border border-slate-200 px-2 py-0.5 text-xs text-slate-700 hover:bg-slate-50"
                title="复制节点 (Ctrl+D)"
              >
                复制
              </button>
            )}
            <button
              type="button"
              onClick={handleDeleteSelected}
              className="rounded border border-rose-200 bg-rose-50 px-2 py-0.5 text-xs text-rose-700 hover:bg-rose-100"
              title="删除选中 (Delete)"
            >
              删除
            </button>
          </div>
        )}
      </div>
    );
  },
);

export default WorkflowCanvas;
