import { writeFile } from 'node:fs/promises';
const backend = process.env.CKBMS_BACKEND_URL || 'http://127.0.0.1:8003';
const frontend = process.env.CKBMS_FRONTEND_URL || 'http://127.0.0.1:5174';
async function get(origin, path) { const r = await fetch(origin + path, { signal: AbortSignal.timeout(15000) }); if (!r.ok) throw new Error(`${path}: ${r.status}`); return r.json(); }
const checks = [];
for (const layer of ['raw', 'refined', 'process', 'device']) {
  const path = `/api/kb/records?layer=${layer}&page_size=2`;
  const [direct, proxied] = await Promise.all([get(backend, path), get(frontend, path)]);
  if (JSON.stringify(direct) !== JSON.stringify(proxied)) throw new Error(`proxy identity mismatch: ${layer}`);
  const row = direct.items[0];
  if (row) {
    const kind = ['raw', 'refined'].includes(layer) ? 'recipe' : layer === 'process' ? 'process' : 'artifact';
    const expertAsset = await get(backend, `/api/assets/${kind}/${encodeURIComponent(row.asset_id)}?revision=${row.revision}`);
    const kbAsset = await get(frontend, `/api/kb/records/${encodeURIComponent(row.key)}`);
    if (expertAsset.asset_id !== kbAsset.summary.asset_id || expertAsset.revision !== kbAsset.summary.revision) throw new Error('expert asset route mismatch');
    checks.push({ layer, total: direct.total, asset_id: row.asset_id, revision: row.revision, proxyEqual: true, expertAssetEqual: true });
  }
}
const report = { at: new Date().toISOString(), mode: 'read-only HTTP, no mutations', backend, frontend, checks };
await writeFile('docs/shared-data-verification.json', JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify(report, null, 2));
