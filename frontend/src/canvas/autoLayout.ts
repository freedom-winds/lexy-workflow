/**
 * Auto-layout utility using dagre (top-to-bottom DAG layout).
 *
 * Implements req.md §6.2.1 item 10 (自动布局).
 */
import dagre from 'dagre';
import type { Edge, Node } from 'reactflow';
import type { WorkflowNodeData } from './WorkflowNodeCard';

/** Default node dimensions used by dagre for spacing calculations. */
const NODE_WIDTH = 220;
const NODE_HEIGHT = 80;

/**
 * Compute a top-to-bottom auto-layout for the given nodes and edges.
 *
 * Returns a new array of nodes with updated positions. The original
 * array is not mutated.
 */
export function autoLayout(
  nodes: Node<WorkflowNodeData>[],
  edges: Edge[],
): Node<WorkflowNodeData>[] {
  if (nodes.length === 0) return nodes;

  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));
  g.setGraph({
    rankdir: 'TB',
    nodesep: 60,
    ranksep: 80,
    marginx: 40,
    marginy: 40,
  });

  for (const node of nodes) {
    g.setNode(node.id, { width: NODE_WIDTH, height: NODE_HEIGHT });
  }

  for (const edge of edges) {
    g.setEdge(edge.source, edge.target);
  }

  dagre.layout(g);

  return nodes.map((node) => {
    const pos = g.node(node.id);
    // dagre returns center coordinates; React Flow uses top-left.
    return {
      ...node,
      position: {
        x: pos.x - NODE_WIDTH / 2,
        y: pos.y - NODE_HEIGHT / 2,
      },
    };
  });
}
