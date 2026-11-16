const test = require("node:test");
const assert = require("node:assert/strict");
const {
  normalizeGraph,
  deriveVisibleGraph,
  collectExpandedBranch
} = require("../static/graph_state.js");

function graph(nodes, edges) {
  return normalizeGraph({
    nodes: nodes.map(data => ({ data })),
    edges: edges.map(data => ({ data }))
  });
}

test("expansions add children without replacing the overview", () => {
  const base = graph(
    [{ id: "dish", layer: "L0" }, { id: "tag", layer: "L1" }],
    [{ source: "dish", target: "tag", relation: "标签" }]
  );
  const expansions = new Map([
    ["dish", graph([{ id: "phase", layer: "L2" }], [{ source: "dish", target: "phase", relation: "包含" }])]
  ]);

  const visible = deriveVisibleGraph(base, expansions, new Set(["dish"]));
  assert.deepEqual(visible.nodes.map(node => node.data.id).sort(), ["dish", "phase", "tag"]);
  assert.equal(visible.edges.length, 2);
});

test("nested expansion is visible only while its ancestor remains expanded", () => {
  const base = graph([{ id: "dish", layer: "L0" }], []);
  const expansions = new Map([
    ["dish", graph([{ id: "phase", layer: "L2" }], [{ source: "dish", target: "phase" }])],
    ["phase", graph([{ id: "abstract", layer: "L3" }], [{ source: "phase", target: "abstract" }])]
  ]);

  const open = deriveVisibleGraph(base, expansions, new Set(["dish", "phase"]));
  assert.deepEqual(open.nodes.map(node => node.data.id).sort(), ["abstract", "dish", "phase"]);

  const collapsed = deriveVisibleGraph(base, expansions, new Set(["phase"]));
  assert.deepEqual(collapsed.nodes.map(node => node.data.id), ["dish"]);
});

test("collapsing a node identifies every expanded descendant", () => {
  const expansions = new Map([
    ["dish", graph([{ id: "phase" }], [{ source: "dish", target: "phase" }])],
    ["phase", graph([{ id: "abstract" }], [{ source: "phase", target: "abstract" }])],
    ["abstract", graph([{ id: "step" }], [{ source: "abstract", target: "step" }])]
  ]);
  const expanded = new Set(["dish", "phase", "abstract"]);

  assert.deepEqual(
    [...collectExpandedBranch("dish", expansions, expanded)].sort(),
    ["abstract", "dish", "phase"]
  );
});
