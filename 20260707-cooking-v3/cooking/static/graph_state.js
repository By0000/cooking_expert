(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.GraphExpansionModel = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  function edgeId(data) {
    if (data.id) return String(data.id);
    const relation = data.relation || data.label || "";
    return `edge:${data.source}->${data.target}:${relation}`;
  }

  function normalizeGraph(data) {
    const nodeMap = new Map();
    const edgeMap = new Map();

    (data.nodes || []).forEach(node => {
      const nodeData = { ...(node.data || node) };
      if (nodeData.id != null) nodeMap.set(String(nodeData.id), { data: nodeData });
    });
    (data.edges || []).forEach(edge => {
      const sourceData = edge.data || edge;
      if (sourceData.source == null || sourceData.target == null) return;
      const edgeData = {
        ...sourceData,
        source: String(sourceData.source),
        target: String(sourceData.target),
        relation: sourceData.relation || sourceData.label || ""
      };
      edgeData.id = edgeId(edgeData);
      edgeMap.set(edgeData.id, { data: edgeData });
    });

    return { nodes: [...nodeMap.values()], edges: [...edgeMap.values()] };
  }

  function deriveVisibleGraph(baseElements, expansions, expandedNodeIds) {
    const nodeMap = new Map((baseElements.nodes || []).map(node => [String(node.data.id), node]));
    const edgeMap = new Map((baseElements.edges || []).map(edge => [edgeId(edge.data), edge]));
    let changed = true;

    while (changed) {
      changed = false;
      expandedNodeIds.forEach(nodeId => {
        if (!nodeMap.has(String(nodeId))) return;
        const expansion = expansions.get(String(nodeId));
        if (!expansion) return;
        expansion.nodes.forEach(node => {
          const id = String(node.data.id);
          if (!nodeMap.has(id)) changed = true;
          nodeMap.set(id, node);
        });
      });
    }

    expandedNodeIds.forEach(nodeId => {
      if (!nodeMap.has(String(nodeId))) return;
      const expansion = expansions.get(String(nodeId));
      if (!expansion) return;
      expansion.edges.forEach(edge => {
        if (nodeMap.has(String(edge.data.source)) && nodeMap.has(String(edge.data.target))) {
          edgeMap.set(edgeId(edge.data), edge);
        }
      });
    });

    return { nodes: [...nodeMap.values()], edges: [...edgeMap.values()] };
  }

  function collectExpandedBranch(nodeId, expansions, expandedNodeIds) {
    const branch = new Set();
    const pending = [String(nodeId)];

    while (pending.length) {
      const currentId = pending.pop();
      if (branch.has(currentId)) continue;
      branch.add(currentId);
      const expansion = expansions.get(currentId);
      if (!expansion) continue;
      expansion.nodes.forEach(node => {
        const childId = String(node.data.id);
        if (expandedNodeIds.has(childId)) pending.push(childId);
      });
    }

    return branch;
  }

  return { edgeId, normalizeGraph, deriveVisibleGraph, collectExpandedBranch };
});
