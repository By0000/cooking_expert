export type GraphDisplayNode = { id: string; layer?: string; type?: string };
export type GraphDisplayEdge = { source?: string; target?: string };
export type GraphExpansionRecord<N extends GraphDisplayNode = GraphDisplayNode, E extends GraphDisplayEdge = GraphDisplayEdge> = {
  nodes: N[];
  edges: E[];
  childIds: string[];
};

const visibleLayers = new Set(['L0', 'L1', 'L2', 'L3', 'L4']);

export function filterProcessGraphNodes<T extends GraphDisplayNode>(nodes: T[]) {
  return nodes.filter(node => visibleLayers.has(String(node.layer ?? '')) && String(node.type ?? '').toLowerCase() !== 'state');
}

export function filterProcessGraphEdges<E extends GraphDisplayEdge>(edges: E[], nodes: GraphDisplayNode[]) {
  const visibleIds = new Set(nodes.map(node => node.id));
  return edges.filter(edge => visibleIds.has(String(edge.source ?? '')) && visibleIds.has(String(edge.target ?? '')));
}

export function mergeGraphNodes<N extends GraphDisplayNode>(current: N[], incoming: N[]) {
  const known = new Set(current.map(node => node.id));
  return [...current, ...incoming.filter(node => !known.has(node.id))];
}

export function mergeGraphEdges<E extends GraphDisplayEdge>(current: E[], incoming: E[]) {
  const known = new Set(current.map(edge => `${edge.source}->${edge.target}`));
  return [...current, ...incoming.filter(edge => {
    const key = `${edge.source}->${edge.target}`;
    if (known.has(key)) return false;
    known.add(key);
    return true;
  })];
}

export function collapseGraphBranch<N extends GraphDisplayNode, E extends GraphDisplayEdge>(
  rootId: string,
  nodes: N[],
  edges: E[],
  expanded: string[],
  records: Record<string, GraphExpansionRecord<N, E>>,
) {
  const descendants = new Set<string>();
  const queue = [...(records[rootId]?.childIds ?? [])];
  while (queue.length) {
    const childId = queue.shift();
    if (!childId || descendants.has(childId)) continue;
    descendants.add(childId);
    queue.push(...(records[childId]?.childIds ?? []));
  }

  return {
    nodes: nodes.filter(node => !descendants.has(node.id)),
    edges: edges.filter(edge => !descendants.has(String(edge.source ?? '')) && !descendants.has(String(edge.target ?? ''))),
    expanded: expanded.filter(id => id !== rootId && !descendants.has(id)),
  };
}
