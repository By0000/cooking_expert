import { test, expect } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

const screenshots = 'docs/screenshots';
test.beforeAll(async () => { await mkdir(screenshots, { recursive: true }); });
async function openFirst(page, layer) {
  await page.goto('/#' + layer);
  await page.getByRole('button', { name: '查看详情', exact: true }).first().click();
  await expect(page.getByRole('button', { name: /返回列表/ })).toBeVisible();
  await expect(page.locator('.identity-card')).toBeVisible();
}

test('independent dashboard reads real isolated API statistics', async ({ page }) => {
  const errors = []; page.on('pageerror', error => errors.push(error.message));
  await page.goto('/#dashboard');
  await expect(page.locator('.metric-card').first().locator('strong')).toContainText('1');
  await expect(page.getByText('业务后端连接正常')).toBeVisible();
  await expect(page.locator('iframe')).toHaveCount(0);
  expect(errors).toEqual([]);
  await page.screenshot({ path: screenshots + '/01-dashboard.png', fullPage: true });
});

test('raw list, import errors, TXT creation, async save and reread', async ({ page }) => {
  await page.goto('/#raw');
  await page.screenshot({ path: screenshots + '/02-raw-recipes.png', fullPage: true });
  await page.getByRole('button', { name: /新增菜谱/ }).click();
  await page.locator('input[type=file]').setInputFiles({ name: 'ckbms-text-test.txt', mimeType: 'text/plain', buffer: Buffer.from('CKBMS text test\nIngredients: potato 100g\nSlice and cook.') });
  await page.getByRole('button', { name: '提交菜谱', exact: true }).click();
  await expect(page.getByRole('dialog')).toBeHidden({ timeout: 20000 });
  await expect(page.locator('.table-link').filter({ hasText: 'ckbms-text-test.txt' })).toBeVisible();
  await page.locator('.table-link').filter({ hasText: 'ckbms-text-test.txt' }).click();
  await page.getByRole('textbox', { name: '菜谱原文', exact: true }).fill('CKBMS edited raw text\nSlice and cook carefully.');
  await page.getByRole('button', { name: /保存修改/ }).click();
  await page.getByRole('dialog').getByRole('button', { name: '确 定' }).click();
  await expect(page.getByText('已重新读取保存后的修订。')).toBeVisible({ timeout: 20000 });
  await expect(page.getByRole('textbox', { name: '菜谱原文', exact: true })).toContainText('edited raw text');
});

test('JSON and Markdown imports use original asynchronous recipe API', async ({ page }) => {
  for (const [name, mimeType, content] of [['ckbms-markdown.md', 'text/markdown', '# CKBMS Markdown\nSlice and cook.'], ['ckbms-json.json', 'application/json', '{"name":"CKBMS JSON","ingredients":[],"steps":["cook"]}']]) {
    await page.goto('/#raw');
    await page.getByRole('button', { name: /新增菜谱/ }).click();
    await page.locator('input[type=file]').setInputFiles({ name, mimeType, buffer: Buffer.from(content) });
    await page.getByRole('button', { name: '提交菜谱', exact: true }).click();
    await expect(page.getByRole('dialog')).toBeHidden({ timeout: 20000 });
  }
});

test('invalid JSON keeps the creation draft and rejects submission', async ({ page }) => {
  await page.goto('/#raw'); await page.getByRole('button', { name: /新增菜谱/ }).click();
  await page.locator('input[type=file]').setInputFiles({ name: 'invalid.json', mimeType: 'application/json', buffer: Buffer.from('{broken') });
  await page.getByRole('button', { name: '提交菜谱', exact: true }).click();
  await expect(page.getByText('JSON 格式不正确，请检查后重试。')).toBeVisible();
  await expect(page.getByRole('textbox', { name: '新增菜谱原文' })).toHaveValue('{broken');
});

test('raw recipe edits save directly to the database and survive reload', async ({ page, request }) => {
  const rows = (await (await request.get('/api/kb/records?layer=raw&recipe_id=dish_CKBMS_TEST')).json()).items;
  await page.goto('/#raw?record=' + encodeURIComponent(rows[0].key));
  const editor = page.getByRole('textbox', { name: '菜谱原文', exact: true });
  await expect(editor).toBeEditable();
  const raw = JSON.parse(await editor.inputValue());
  raw.notes = 'Saved directly from CKBMS';
  await editor.fill(JSON.stringify(raw, null, 2));
  const response = page.waitForResponse(r => r.request().method() === 'PATCH' && r.url().includes('/api/kb/records/'));
  await page.getByRole('button', { name: /保存修改/ }).click();
  const savedResponse = await response;
  expect(savedResponse.ok()).toBeTruthy();
  const saved = await savedResponse.json();
  await expect(page.getByText(`原始菜谱已保存到数据库，当前修订 r${saved.revision}`)).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.goto('/#raw?record=' + encodeURIComponent(saved.key));
  await page.reload();
  await expect(editor).toHaveValue(JSON.stringify(raw, null, 2));
  const persisted = await (await request.get('/api/kb/records/' + encodeURIComponent(saved.key))).json();
  expect(persisted.payload).toEqual(raw);
});

test('refined editor preserves zero, saves allowed fields and reads new revision', async ({ page }) => {
  await openFirst(page, 'refined');
  await expect(page.getByRole('button', { name: /新增菜谱/ })).toHaveCount(0);
  const amount = page.getByRole('spinbutton', { name: '食材用量0' });
  // The first record may be a previous test import; every isolated fixture has amount 0.
  await expect(amount).toHaveValue('0');
  await amount.fill('25');
  await page.getByRole('button', { name: /保存修改/ }).click();
  await page.getByRole('dialog').getByRole('button', { name: '确 定' }).click();
  await expect(page.getByText('已重新读取保存后的修订。')).toBeVisible({ timeout: 20000 });
  await expect(page.getByRole('spinbutton', { name: '食材用量0' })).toHaveValue('25');
  await page.screenshot({ path: screenshots + '/03-refined-editor.png', fullPage: true });
});

test('standard process uses a steps table without a graph, saves edits and preserves history', async ({ page, request }) => {
  await openFirst(page, 'process');
  const before = await request.get('/api/kb/records?layer=process&page_size=100');
  const assetId = await page.locator('.identity-card').innerText();
  await expect(page.getByRole('tab', { name: '工艺内容与编辑' })).toBeVisible();
  await expect(page.locator('.graph-node')).toHaveCount(0);
  await expect(page.locator('.graph-edge')).toHaveCount(0);
  await page.getByRole('row').filter({ hasText: 'L2' }).first().getByRole('button', { name: '查看步骤' }).click();
  await page.getByRole('textbox', { name: '节点属性值' }).fill('CKBMS verified stage description');
  await page.screenshot({ path: screenshots + '/04-standard-node-editor.png', fullPage: true });
  const responsePromise = page.waitForResponse(response => response.request().method() === 'PATCH' && response.url().includes('/api/kb/records/'));
  await page.getByRole('button', { name: '保存节点修订' }).click();
  await page.getByRole('dialog').getByRole('button', { name: '确 定' }).click();
  const response = await responsePromise; expect(response.ok()).toBeTruthy(); const saved = await response.json();
  await expect(page.getByText(`已保存并重新读取修订 r${saved.revision}`)).toBeVisible();
  const reread = await request.get('/api/kb/records/' + encodeURIComponent(saved.key));
  expect((await reread.json()).summary.revision).toBe(saved.revision);
  await page.getByRole('tab', { name: /修订历史/ }).click();
  await expect(page.getByRole('button', { name: '查看此版' }).first()).toBeVisible();
});

test('Midea node edit leaves BTBU asset and audit/confirmation fields unchanged', async ({ page, request }) => {
  const list = await (await request.get('/api/kb/records?layer=device&page_size=100')).json();
  const midea = list.items.find(row => row.device_id === 'midea_steam_roast');
  const btbu = list.items.find(row => row.recipe_id === midea.recipe_id && row.device_id === 'btbu_robot');
  const before = await (await request.get('/api/kb/records/' + encodeURIComponent(btbu.key))).json();
  const original = await (await request.get('/api/kb/records/' + encodeURIComponent(midea.key))).json();
  await page.goto('/#device?record=' + encodeURIComponent(midea.key));
  await page.locator('.graph-node').first().click();
  await page.getByRole('textbox', { name: '节点属性值' }).fill('CKBMS updated instruction');
  await page.screenshot({ path: screenshots + '/05-device-node-editor.png', fullPage: true });
  const responsePromise = page.waitForResponse(response => response.request().method() === 'PATCH');
  await page.getByRole('button', { name: '保存节点修订' }).click(); await page.getByRole('dialog').getByRole('button', { name: '确 定' }).click();
  const saved = await (await responsePromise).json();
  await expect(page.getByText(`已保存并重新读取修订 r${saved.revision}`)).toBeVisible();
  const after = await (await request.get('/api/kb/records/' + encodeURIComponent(btbu.key))).json();
  expect(after.payload).toEqual(before.payload);
  const updated = await (await request.get('/api/kb/records/' + encodeURIComponent(saved.key))).json();
  expect(updated.payload.payload.cooking_workflow[0].requires_confirmation).toBe(original.payload.payload.cooking_workflow[0].requires_confirmation);
  expect(updated.payload.payload.warnings).toEqual(original.payload.payload.warnings);
});

test('BTBU and OpenFire are graphical and unsupported edits remain disabled', async ({ page, request }) => {
  const list = await (await request.get('/api/kb/records?layer=device&page_size=100')).json();
  for (const id of ['btbu_robot', 'openfire_household']) {
    const row = list.items.find(item => item.device_id === id);
    await page.goto('/#device?record=' + encodeURIComponent(row.key));
    await page.locator('.graph-node').first().click();
    await expect(page.getByText('只读节点', { exact: true })).toBeVisible();
    await expect(page.getByRole('button', { name: '保存节点修订' })).toHaveCount(0);
    await page.screenshot({ path: `${screenshots}/06-${id}-graph.png`, fullPage: true });
  }
});

test('archive and restore standard version using impact check and recycle UI', async ({ page, request }) => {
  await openFirst(page, 'process');
  await page.getByRole('button', { name: '独立归档', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: '确 定' }).click();
  await expect(page.getByText('记录已归档，历史资产保留。')).toBeVisible();
  await page.goto('/#recycle');
  await expect(page.getByRole('button', { name: '查看并恢复' }).first()).toBeVisible();
  await page.screenshot({ path: screenshots + '/07-recycle-bin.png', fullPage: true });
  await page.getByRole('button', { name: '查看并恢复' }).first().click();
  await page.getByRole('button', { name: '恢复记录', exact: true }).click();
  await expect(page.getByText('归档已恢复，未提升历史版本。')).toBeVisible();
});

test('knowledge graph displays stored asset nodes without calling generation endpoints', async ({ page }) => {
  const unsafe = []; page.on('request', r => { if (/\/graph(?:\/project|\/generate)?(?:\?|$)/.test(r.url())) unsafe.push(r.url()); });
  await page.goto('/#graphs');
  await page.getByRole('textbox', { name: '搜索图谱菜名或编号' }).fill('ZZZ_NO_SAVED_GRAPH');
  await page.getByRole('button', { name: /^查\s*询$/ }).click();
  await expect(page.getByText('暂无已存储的图谱资产')).toBeVisible();
  await page.getByRole('textbox', { name: '搜索图谱菜名或编号' }).fill('隔离验收菜谱');
  await page.getByRole('button', { name: /^查\s*询$/ }).click();
  await page.getByRole('row').filter({ hasText: '隔离验收菜谱' }).getByRole('button', { name: '查看图谱' }).click();
  await expect(page.locator('.graph-node').first()).toBeVisible();
  await expect(page.getByText('图谱来源版本', { exact: true })).toBeVisible();
  expect(unsafe).toEqual([]);
  await page.screenshot({ path: screenshots + '/08-knowledge-graph.png', fullPage: true });
  await page.getByRole('button', { name: '返回列表' }).click();
  await expect(page.getByRole('textbox', { name: '搜索图谱菜名或编号' })).toHaveValue('隔离验收菜谱');
});

test('graph list contains saved graph assets only and searches beyond 100 records', async ({ page }) => {
  const rows = Array.from({ length: 105 }, (_, index) => ({ recipe_id: `dish_${index}`, name: index < 2 ? '冬笋炒肉丝' : `菜谱${index}`, asset_id: `recipe:${index}`, revision: 1, revision_status: 'valid' }));
  const calls = [];
  await page.route('**/api/kb/graph-records?*', async route => {
    const params = new URL(route.request().url()).searchParams;
    calls.push(Number(params.get('page')));
    const q = params.get('q') || '';
    const items = rows.filter(row => `${row.name} ${row.recipe_id}`.includes(q));
    const size = Number(params.get('page_size'));
    const start = (Number(params.get('page')) - 1) * size;
    await route.fulfill({ json: { items: items.slice(start, start + size), total: items.length } });
  });
  await page.goto('/#graphs');
  await expect(page.getByText('共 105 条图谱资产')).toBeVisible();
  await page.getByRole('button', { name: '下一页' }).click();
  await expect(page.getByRole('cell', { name: 'dish_12', exact: true })).toBeVisible();
  expect(calls).toContain(2);
  await page.getByRole('textbox', { name: '搜索图谱菜名或编号' }).fill('冬笋炒肉丝');
  await page.getByRole('button', { name: /^查\s*询$/ }).click();
  await expect(page.getByText('共 2 条图谱资产')).toBeVisible();
  await expect(page.getByRole('button', { name: '查看图谱', exact: true })).toHaveCount(2);
  await page.getByRole('textbox', { name: '搜索图谱菜名或编号' }).fill('dish_104');
  await page.getByRole('textbox', { name: '搜索图谱菜名或编号' }).press('Enter');
  await expect(page.getByRole('cell', { name: 'dish_104', exact: true })).toBeVisible();
  await page.getByRole('button', { name: /^清\s*空$/ }).click();
  await expect(page.getByText('共 105 条图谱资产')).toBeVisible();
});

test('mobile navigation collapses and standalone pages remain usable', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 }); await page.goto('/#dashboard');
  await expect(page.locator('.ant-layout-sider-collapsed')).toBeVisible();
  await expect(page.locator('.metric-card').first()).toBeVisible();
  await page.screenshot({ path: screenshots + '/09-mobile.png', fullPage: true });
});

test('refined and device archives preserve other layers and restore through original API', async ({ request }) => {
  const refined = (await (await request.get('/api/kb/records?layer=refined&recipe_id=dish_CKBMS_TEST')).json()).items[0];
  const rawBefore = await (await request.get('/api/recipes/dish_CKBMS_TEST')).json();
  const url = '/api/kb/records/' + encodeURIComponent(refined.key);
  expect((await request.delete(url + `?base_revision=${refined.revision}&reason=isolated-test`)).ok()).toBeTruthy();
  const rawAfter = await (await request.get('/api/recipes/dish_CKBMS_TEST')).json();
  expect(rawAfter.layers.raw).toEqual(rawBefore.layers.raw);
  expect(rawAfter.deleted).toBe(false);
  expect((await request.post(url + '/restore')).ok()).toBeTruthy();
  const devices = (await (await request.get('/api/kb/records?layer=device&recipe_id=dish_CKBMS_TEST')).json()).items;
  const btbu = devices.find(row => row.device_id === 'btbu_robot'), midea = devices.find(row => row.device_id === 'midea_steam_roast');
  const other = await (await request.get('/api/kb/records/' + encodeURIComponent(midea.key))).json();
  const deviceUrl = '/api/kb/records/' + encodeURIComponent(btbu.key);
  expect((await request.delete(deviceUrl + `?base_revision=${btbu.revision}`)).ok()).toBeTruthy();
  const after = await (await request.get('/api/kb/records/' + encodeURIComponent(midea.key))).json();
  expect(after.payload).toEqual(other.payload);
  expect((await request.post(deviceUrl + '/restore')).ok()).toBeTruthy();
});

test('whole recipe delete and restore work inside the independent frontend', async ({ page, request }) => {
  const rows = (await (await request.get('/api/kb/records?layer=raw&recipe_id=dish_CKBMS_TEST')).json()).items;
  await page.goto('/#raw?record=' + encodeURIComponent(rows[0].key));
  await page.getByRole('button', { name: '整菜删除', exact: true }).click();
  await expect(page.getByText('整道菜移入回收站', { exact: true })).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: '确 定' }).click();
  await expect(page.getByText('记录已归档，历史资产保留。')).toBeVisible();
  await page.getByRole('button', { name: '恢复记录', exact: true }).click();
  await expect(page.getByText('归档已恢复，未提升历史版本。')).toBeVisible();
});

test('async failure keeps draft and surfaces error without reporting success', async ({ page }) => {
  await page.goto('/#raw'); await page.getByRole('button', { name: /新增菜谱/ }).click();
  await page.getByRole('textbox', { name: '新增菜谱原文' }).fill('TEST_ASYNC_FAILURE');
  await page.getByRole('button', { name: '提交菜谱' }).click();
  await expect(page.getByText(/任务 .* · failed/)).toBeVisible({ timeout: 10000 });
  await expect(page.getByRole('textbox', { name: '新增菜谱原文' })).toHaveValue('TEST_ASYNC_FAILURE');
});

test('stale edit conflict is rejected and task ledger remains empty', async ({ request }) => {
  const row = (await (await request.get('/api/kb/records?layer=process&recipe_id=dish_CKBMS_TEST')).json()).items[0];
  const document = await (await request.get('/api/kb/records/' + encodeURIComponent(row.key))).json();
  const selector = { function_id: document.payload.root_function.children[0].function_id };
  const url = '/api/kb/records/' + encodeURIComponent(row.key);
  const data = { base_revision: row.revision, selector, changes: { description: 'first edit' } };
  expect((await request.patch(url, { data })).ok()).toBeTruthy();
  expect((await request.patch(url, { data: { ...data, changes: { description: 'stale edit' } } })).status()).toBe(409);
  const tasks = await (await request.get('/api/execution-tasks')).json(); expect(tasks).toEqual([]);
});
