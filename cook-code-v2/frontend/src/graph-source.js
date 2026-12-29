// Display adaptation only: preserve declared hierarchy and dependencies, never write projections.
export function hierarchyGraph(source) {
  if (Array.isArray(source?.nodes) && Array.isArray(source?.relationships)) return source;
  const rid = source?.recipe_id || source?.dish?.dish_id;
  if (!rid || !Array.isArray(source.phases) || !source.abstracts || !source.steps) return null;
  const nodes = [], relationships = [], steps = new Map();
  const add = (label, key, properties) => { nodes.push({ label, key, properties }); return [label, key]; };
  const edge = (from, to, type) => relationships.push({ from, to, type, properties: {} });
  const recipe = add('Recipe', rid, { name: source.name || source.dish?.name, level: 'L0' });
  (source.tags || []).forEach((tag, i) => { const node = add('Tag', `${rid}:tag:${i}`, { ...tag, name: `${tag.dimension}：${tag.value}`, level: 'L1' }); edge(recipe, node, 'HAS_TAG'); });
  source.phases.forEach(phase => {
    const phaseRef = add('Phase', `${rid}:phase:${phase.ord}`, { ...phase, level: 'L2' }); edge(recipe, phaseRef, 'HAS_PHASE');
    (source.abstracts[String(phase.ord)] || []).forEach((abstract, i) => {
      const key = `${rid}_ph${phase.ord}_ab${i}`, abstractRef = add('Abstract', key, { ...abstract, level: 'L3' }); edge(phaseRef, abstractRef, 'HAS_ABSTRACT');
      (source.steps[key] || []).forEach(step => {
        const ref = add('Hyperedge', `${key}/${step.step_id}`, { ...step, level: 'L4' }); edge(abstractRef, ref, 'HAS_STEP'); steps.set(`${key}/${step.step_id}`, { ref, step, key });
      });
    });
  });
  steps.forEach(({ ref, step, key }) => (step.depends_on || []).forEach(dependency => {
    const target = steps.get(`${key}/${dependency}`) || steps.get(dependency);
    if (target) edge(target.ref, ref, 'DEPENDS_ON');
  }));
  return { recipe_id: rid, nodes, relationships, display_source: 'declared_hierarchy' };
}

export function decodeLegacyGraph(asset) {
  const body = asset?.payload || asset;
  if (body?.original_file_base64) {
    const binary = atob(body.original_file_base64);
    return JSON.parse(new TextDecoder().decode(Uint8Array.from(binary, value => value.charCodeAt(0))));
  }
  return body;
}
