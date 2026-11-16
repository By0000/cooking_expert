import assert from 'node:assert/strict';
import { collapseGraphBranch, filterProcessGraphEdges, filterProcessGraphNodes } from '../src/services/graphDisplay.ts';

const nodes = [
  { id: 'dish', type: 'dish', layer: 'L0' },
  { id: 'phase-a', type: 'phase', layer: 'L2' },
  { id: 'step-a', type: 'step', layer: 'L4' },
  { id: 'state-a', type: 'state', layer: '状态' },
  { id: 'phase-b', type: 'phase', layer: 'L2' },
  { id: 'step-b', type: 'step', layer: 'L4' },
];
const edges = [
  { source: 'dish', target: 'phase-a' },
  { source: 'phase-a', target: 'step-a' },
  { source: 'step-a', target: 'state-a' },
  { source: 'dish', target: 'phase-b' },
  { source: 'phase-b', target: 'step-b' },
];

const visibleNodes = filterProcessGraphNodes(nodes);
assert.deepEqual(visibleNodes.map(node => node.id), ['dish', 'phase-a', 'step-a', 'phase-b', 'step-b']);
const visibleEdges = filterProcessGraphEdges(edges, visibleNodes);
assert.equal(visibleEdges.some(edge => edge.target === 'state-a'), false);
assert.equal(visibleEdges.length, 4);

const collapsed = collapseGraphBranch('phase-a', visibleNodes, visibleEdges, ['dish', 'phase-a', 'step-a', 'phase-b'], {
  'phase-a': { nodes: [nodes[2]], edges: [edges[1]], childIds: ['step-a'] },
  'step-a': { nodes: [], edges: [], childIds: [] },
  'phase-b': { nodes: [nodes[5]], edges: [edges[4]], childIds: ['step-b'] },
});
assert.equal(collapsed.nodes.some(node => node.id === 'step-a'), false);
assert.equal(collapsed.nodes.some(node => node.id === 'step-b'), true);
assert.deepEqual(collapsed.expanded, ['dish', 'phase-b']);

console.log('PASS graph display hides status nodes and edges');
console.log('PASS collapsing a node preserves other expanded branches');
