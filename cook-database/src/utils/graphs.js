// Read-only display adapters. No instruction strings are ever evaluated.
export function processGraph(document) {
  const nodes = [], edges = [], unresolved = [];
  const visit = (node, parent, depth = 0, scope = '') => {
    if (!node?.function_id) return;
    const id = node.function_id;
    const group = node.kind === 'abstract' ? id : scope;
    nodes.push({ id, label: node.name || id, type: node.level || '函数', depth, raw: node, selector: { function_id: id }, editable: node.level === 'L2' && node.kind === 'stage', value: node.params?.description ?? '', scope: group });
    if (parent) edges.push({ source: parent, target: id, kind: 'contains', label: '包含' });
    for (const child of node.children || []) visit(child, id, depth + 1, group);
  };
  visit(document?.root_function);
  for (const node of nodes) {
    const deps = [...new Set([...(node.raw.params?.depends_on || []), ...(node.raw.constraints?.depends_on || [])])];
    for (const dep of deps) {
      const exact = nodes.filter(n => n.id === dep);
      const matches = exact.length ? exact : nodes.filter(n => n.scope === node.scope && n.raw.params?.step_id === dep);
      if (matches.length === 1) edges.push({ source: matches[0].id, target: node.id, kind: 'dependency', label: '依赖' });
      else unresolved.push(`${node.id}: ${dep}`);
    }
  }
  return { nodes, edges, unresolved };
}

export function parseBtbu(call) {
  const sleep = /^device\.sleep\(duration_ms=(\d+)\)$/.exec(call || '');
  if (sleep && Number.isSafeInteger(Number(sleep[1]))) return { kind: 'sleep', duration: Number(sleep[1]) };
  return null;
}

export function deviceGraph(document) {
  const body = document?.payload || document || {}, nodes = [], edges = [];
  const calls = body.execution?.calls;
  if (Array.isArray(calls)) {
    let group = '';
    calls.forEach((call, index) => {
      if (typeof call === 'string' && call.startsWith('#')) { group = call.slice(1).trim(); return; }
      nodes.push({ id: `call-${index}`, label: String(call), type: parseBtbu(call) ? '等待调用' : '设备调用 · 只读', depth: 0, raw: call, selector: { index }, editable: false, group, value: parseBtbu(call)?.duration });
    });
  } else if (Array.isArray(body.cooking_workflow)) {
    const openfire = body.device_type === 'openfire' || document?.device_id === 'openfire_household';
    const midea = body.device_type === 'midea' || document?.device_id === 'midea_steam_roast';
    body.cooking_workflow.forEach((step, index) => nodes.push({ id: step.step_id || `step-${index}`, label: step.instruction || step.action || '工作流步骤', type: step.action || '步骤', raw: step, selector: { index }, editable: midea && !openfire, value: step.instruction || '', depth: 0 }));
    for (const node of nodes) for (const dep of [...new Set([...(node.raw.depends_on || []), ...(node.raw.preconditions || [])])]) if (nodes.some(n => n.id === dep)) edges.push({ source: dep, target: node.id, kind: 'dependency', label: '前置' });
    if (openfire) {
      for (const condition of body.conditions || []) {
        const id = `condition:${condition.condition_id}`;
        nodes.push({ id, label: `${condition.property || condition.condition_type} ${condition.operator || ''} ${condition.expected_value ?? ''} ${condition.unit || ''}`, type: '条件', depth: 1, raw: condition, editable: false });
        if (nodes.some(n => n.id === condition.target_ref)) edges.push({ source: condition.target_ref, target: id, kind: 'condition', label: '条件绑定' });
      }
      for (const binding of body.equipment_bindings || []) {
        const id = `equipment:${binding.equipment_id}`;
        nodes.push({ id, label: binding.name || binding.equipment_id, type: '设备绑定', depth: 2, raw: binding, editable: false });
        for (const step of body.cooking_workflow) if (step.equipment_refs?.includes(binding.equipment_id)) edges.push({ source: id, target: step.step_id, kind: 'binding', label: '资源' });
      }
    }
  }
  const sequence = nodes.filter(n => !['条件', '设备绑定'].includes(n.type));
  for (let i = 1; i < sequence.length; i++) edges.push({ source: sequence[i - 1].id, target: sequence[i].id, kind: 'sequence', label: '文件顺序' });
  return { nodes, edges, warnings: body.execution?.warnings || body.warnings || [] };
}

export function decodeGraph(asset) {
  let value = asset?.payload || asset;
  if (value?.original_file_base64) {
    value = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(value.original_file_base64), c => c.charCodeAt(0))).replace(/^\uFEFF/, ''));
  }
  if (value?.nodes || value?.projection?.nodes) return semanticGraph(value);
  if (value?.root_function) return processGraph(value);
  if (value?.payload && !value.phases) return decodeGraph(value.payload);
  const rid = value?.recipe_id || value?.dish?.dish_id;
  if (!rid || !Array.isArray(value.phases)) return { nodes: [], edges: [] };
  const nodes = [{ id: rid, label: value.name || value.dish?.name || rid, type: '菜谱', depth: 0, raw: value }], edges = [];
  for (const phase of value.phases) {
    const pid = `${rid}:phase:${phase.ord}`;
    nodes.push({ id: pid, label: phase.name, type: '阶段', depth: 1, raw: phase }); edges.push({ source: rid, target: pid, kind: 'contains', label: '包含' });
    (value.abstracts?.[String(phase.ord)] || []).forEach((abstract, index) => {
      const aid = `${rid}_ph${phase.ord}_ab${index}`;
      nodes.push({ id: aid, label: abstract.name, type: '抽象步骤', depth: 2, raw: abstract }); edges.push({ source: pid, target: aid, kind: 'contains', label: '包含' });
      for (const step of value.steps?.[aid] || []) { const sid = `${aid}/${step.step_id}`; nodes.push({ id: sid, label: step.name, type: '具体步骤', depth: 3, raw: step }); edges.push({ source: aid, target: sid, kind: 'contains', label: '包含' }); }
    });
  }
  return { nodes, edges };
}

export function semanticGraph(value) {
  const document = value.projection || value;
  const identity = node => JSON.stringify([node.label, node.key]);
  const types = [...new Set((document.nodes || []).map(n => n.label))];
  return {
    nodes: (document.nodes || []).map(n => ({ id: identity(n), label: n.properties?.name || n.key, type: n.label, depth: types.indexOf(n.label), raw: n })),
    edges: (document.relationships || []).map(e => ({ source: JSON.stringify(e.from), target: JSON.stringify(e.to), kind: 'relation', label: e.type, raw: e })),
  };
}

export function layoutGraph(graph) {
  // Keep the saved layer order readable as a top-to-bottom graph: each depth
  // is a horizontal band and nodes in the same band are arranged left to right.
  const countByDepth = new Map(), positions = new Map();
  for (const node of graph.nodes) {
    const depth = node.depth || 0, row = countByDepth.get(depth) || 0;
    countByDepth.set(depth, row + 1);
    positions.set(node.id, { x: 30 + row * 290, y: 38 + depth * 106 });
  }
  return { positions, width: Math.max(850, Math.max(0, ...countByDepth.values()) * 290 + 20), height: Math.max(430, (Math.max(0, ...countByDepth.keys()) + 1) * 106 + 35) };
}
