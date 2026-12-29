import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdir, readFile } from 'node:fs/promises';
async function sourceFiles(root) {
  const files = [];
  for (const entry of await readdir(root, { withFileTypes: true })) {
    if (entry.isDirectory()) files.push(...await sourceFiles(`${root}/${entry.name}`));
    else files.push(`${root}/${entry.name}`);
  }
  return files;
}
test('production frontend is independent, HTTP-only, and cannot dispatch devices', async () => {
  for (const path of await sourceFiles('src')) {
    const text = await readFile(path, 'utf8');
    assert(!/<iframe\b/i.test(text), path);
    assert(!text.includes('localStorage'), path);
    assert(!text.includes('cook-code-v2'), path);
    assert(!text.includes('execution-tasks'), path);
    assert(!/\beval\s*\(|new Function\s*\(/.test(text), path);
    assert(!/from\s+['"](?:node:)?(?:fs|sqlite)/.test(text), path);
  }
});
test('all seven navigation entries are present in independent shell', async () => {
  const source = await readFile('src/layouts/MainLayout.jsx', 'utf8');
  for (const key of ['dashboard', 'raw', 'refined', 'process', 'device', 'graphs', 'recycle']) assert(source.includes(`'${key}'`));
  const vite = await readFile('vite.config.js', 'utf8');
  assert(vite.includes('5174')); assert(vite.includes('CKBMS_BACKEND_URL'));
});
