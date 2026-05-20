"""DAG construction and cycle detection (req.md §13.1).

Builds a directed acyclic graph from workflow nodes and edges,
performs topological sort to determine execution order, and
detects cycles that would make execution impossible.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any


class CycleDetectedError(Exception):
    """Raised when the workflow graph contains a cycle."""

    def __init__(self, cycle_nodes: list[str]) -> None:
        self.cycle_nodes = cycle_nodes
        super().__init__(
            f"Workflow contains a cycle involving nodes: {', '.join(cycle_nodes)}"
        )


@dataclass
class DAGNode:
    """A node in the execution DAG."""

    id: str
    type: str
    config: dict[str, Any] = field(default_factory=dict)
    upstream: list[str] = field(default_factory=list)
    downstream: list[str] = field(default_factory=list)


@dataclass
class ExecutionDAG:
    """Represents the workflow as a DAG with topological ordering."""

    nodes: dict[str, DAGNode]
    execution_order: list[str]
    root_nodes: list[str]  # nodes with no upstream (entry points)
    leaf_nodes: list[str]  # nodes with no downstream (exit points)


def build_dag(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
) -> ExecutionDAG:
    """Build an ExecutionDAG from workflow nodes and edges.

    Args:
        nodes: List of node dicts (must have 'id' and 'type' at minimum).
        edges: List of edge dicts (must have 'source' and 'target').

    Returns:
        ExecutionDAG with topologically sorted execution order.

    Raises:
        CycleDetectedError: If the graph contains a cycle.
        ValueError: If edges reference non-existent nodes.
    """
    # Build node lookup
    dag_nodes: dict[str, DAGNode] = {}
    for node in nodes:
        node_id = node["id"]
        dag_nodes[node_id] = DAGNode(
            id=node_id,
            type=node.get("type", "unknown"),
            config=node,
        )

    # Build adjacency from edges
    for edge in edges:
        source = edge["source"]
        target = edge["target"]
        if source not in dag_nodes:
            raise ValueError(f"Edge references non-existent source node: {source}")
        if target not in dag_nodes:
            raise ValueError(f"Edge references non-existent target node: {target}")
        dag_nodes[source].downstream.append(target)
        dag_nodes[target].upstream.append(source)

    # Topological sort using Kahn's algorithm (BFS)
    in_degree: dict[str, int] = {nid: 0 for nid in dag_nodes}
    for node in dag_nodes.values():
        for downstream_id in node.downstream:
            in_degree[downstream_id] += 1

    # Start with nodes that have no incoming edges
    queue: deque[str] = deque()
    for nid, degree in in_degree.items():
        if degree == 0:
            queue.append(nid)

    execution_order: list[str] = []
    while queue:
        node_id = queue.popleft()
        execution_order.append(node_id)
        for downstream_id in dag_nodes[node_id].downstream:
            in_degree[downstream_id] -= 1
            if in_degree[downstream_id] == 0:
                queue.append(downstream_id)

    # If not all nodes are in the order, there's a cycle
    if len(execution_order) != len(dag_nodes):
        # Find nodes involved in the cycle (those not in execution_order)
        sorted_set = set(execution_order)
        cycle_nodes = [nid for nid in dag_nodes if nid not in sorted_set]
        raise CycleDetectedError(cycle_nodes)

    # Identify root and leaf nodes
    root_nodes = [nid for nid, node in dag_nodes.items() if not node.upstream]
    leaf_nodes = [nid for nid, node in dag_nodes.items() if not node.downstream]

    return ExecutionDAG(
        nodes=dag_nodes,
        execution_order=execution_order,
        root_nodes=root_nodes,
        leaf_nodes=leaf_nodes,
    )


def validate_dag(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
) -> tuple[bool, str | None]:
    """Validate that nodes and edges form a valid DAG.

    Returns:
        Tuple of (is_valid, error_message). error_message is None if valid.
    """
    try:
        build_dag(nodes, edges)
        return True, None
    except CycleDetectedError as e:
        return False, str(e)
    except ValueError as e:
        return False, str(e)
