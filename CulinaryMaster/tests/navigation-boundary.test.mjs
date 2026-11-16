import assert from 'node:assert/strict';
import { sectionOf, isCrossDomain, guardNavigation } from '../src/navigation/contract.ts';
import { legacyPageKeyMap } from '../src/types/routing.ts';

const cases = [];
function test(name, run) { cases.push({ name, run }); }

test('跨端导航被拒绝并返回原因', () => {
  for (const [from, to] of [['admin', 'user'], ['user', 'admin']]) {
    const result = guardNavigation(from, to);
    assert.equal(result.allowed, false);
    assert.ok(result.reason);
  }
});

test('首页与任一端之间允许导航', () => {
  for (const [from, to] of [['home', 'user'], ['home', 'admin'], ['user', 'home'], ['admin', 'home']]) {
    assert.deepEqual(guardNavigation(from, to), { allowed: true });
  }
});

test('同端导航允许', () => {
  for (const [from, to] of [['user', 'user'], ['admin', 'admin'], ['home', 'home']]) {
    assert.deepEqual(guardNavigation(from, to), { allowed: true });
  }
});

test('页面键解析与跨端判定符合导航契约', () => {
  assert.equal(sectionOf('home'), 'home');
  assert.equal(sectionOf('user:execution'), 'user');
  assert.equal(sectionOf('admin:recipe-library'), 'admin');
  assert.equal(isCrossDomain('admin', 'user'), true);
  assert.equal(isCrossDomain('home', 'user'), false);
});

test('九个遗留页面键均映射到正确目标端', () => {
  const expected = {
    home: ['home', 'home'],
    replication: ['user:video-to-recipe', 'user'],
    recipes: ['user:recipe-to-graph', 'user'],
    videos: ['admin:video-library', 'admin'],
    devices: ['admin:device-library', 'admin'],
    processFiles: ['user:recipe-to-process', 'user'],
    execution: ['user:execution', 'user'],
    modeling: ['user:execution', 'user'],
    qa: ['user:cooking-qa', 'user'],
  };
  assert.deepEqual(Object.keys(legacyPageKeyMap).sort(), Object.keys(expected).sort());
  for (const [legacyKey, [mappedKey, section]] of Object.entries(expected)) {
    assert.equal(legacyPageKeyMap[legacyKey], mappedKey);
    assert.equal(sectionOf(legacyPageKeyMap[legacyKey]), section);
  }
});

for (const { name, run } of cases) {
  await run();
  console.log(`PASS ${name}`);
}
console.log(`${cases.length} navigation contract checks passed`);
