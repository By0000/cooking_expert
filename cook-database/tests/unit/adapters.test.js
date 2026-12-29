import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deviceGraph, layoutGraph, parseBtbu, processGraph, semanticGraph, decodeGraph } from '../../src/utils/graphs.js';
import { diffFields, inputPayload } from '../../src/utils/data.js';

test('standard graph contains hierarchy and scoped dependency edges', () => {
  const leaf = (id, step, deps = []) => ({ function_id: id, name: id, level: 'L4', kind: 'leaf', params: { step_id: step, depends_on: deps }, children: [] });
  const graph = processGraph({ root_function: { function_id: 'root', children: [{ function_id: 'stage', kind: 'stage', level: 'L2', params: { description: 'prepare' }, children: [{ function_id: 'abstract', kind: 'abstract', children: [leaf('a', 's0'), leaf('b', 's1', ['s0'])] }] }] } });
  assert.equal(graph.nodes.length, 5); assert.equal(graph.edges.filter(e => e.kind === 'contains').length, 4);
  assert.deepEqual(graph.edges.find(e => e.kind === 'dependency'), { source: 'a', target: 'b', kind: 'dependency', label: '依赖' });
  assert.equal(layoutGraph(graph).positions.size, 5);
});
test('BTBU comments group nodes and unrecognized calls remain read only', () => {
  const graph = deviceGraph({ payload: { execution: { calls: ['# prepare', 'device.sleep(duration_ms=0)', 'unknown()', 'device.cooking(set_power=1500)'] } } });
  assert.equal(graph.nodes.length, 3); assert.equal(graph.nodes[0].selector.index, 1);
  assert.equal(graph.nodes[0].group, 'prepare'); assert(graph.nodes.every(n => !n.editable));
  assert.equal(parseBtbu('device.sleep(duration_ms=0)').duration, 0);
  assert.equal(parseBtbu('device.sleep(duration_ms=5); other()'), null);
});
test('Midea edit adapter preserves step identities and OpenFire conditions remain read only', () => {
  const body = { device_type: 'midea', cooking_workflow: [{ step_id: 'S1', instruction: 'confirm', requires_confirmation: true }, { step_id: 'S2', preconditions: ['S1'], instruction: 'cook' }] };
  const graph = deviceGraph({ payload: body });
  assert(graph.nodes[0].editable); assert.equal(graph.nodes[0].selector.index, 0); assert.equal(graph.edges.length, 2);
  const openfire = deviceGraph({ payload: { ...body, device_type: 'openfire', conditions: [{ condition_id: 'C1', target_ref: 'S2', property: 'temperature', expected_value: 80 }] } });
  assert(openfire.nodes.every(n => !n.editable)); assert(openfire.edges.some(e => e.kind === 'condition'));
});
test('graph JSON adapters preserve actual node and relation identities', () => {
  const document = { nodes: [{ label: 'Recipe', key: 'r', properties: { name: 'recipe' } }, { label: 'Action', key: 'a', properties: { name: 'cut' } }], relationships: [{ from: ['Recipe', 'r'], to: ['Action', 'a'], type: 'HAS_ACTION' }] };
  assert.equal(semanticGraph(document).edges.length, 1); assert.equal(decodeGraph({ payload: document }).nodes.length, 2);
});
test('input sizes, invalid JSON and empty input are rejected before submitting', () => {
  assert.throws(() => inputPayload('{bad', 'structured_json'), /JSON/);
  assert.throws(() => inputPayload(' ', 'text'));
  assert.throws(() => inputPayload('中'.repeat(700000), 'text'), /2 MiB/);
  assert.equal(inputPayload('# recipe', 'markdown'), '# recipe');
  assert.deepEqual(inputPayload('{"name":"x"}', 'structured_json'), { name: 'x' });
});
test('diff preserves zero and null values', () => {
  assert.deepEqual(diffFields({ amount: null }, { amount: 0 }), [{ path: 'amount', before: null, after: 0 }]);
});
