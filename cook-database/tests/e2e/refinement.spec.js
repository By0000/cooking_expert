import { test, expect } from '@playwright/test';

test('new management recipe saves immediately and displays durable pending refinement', async ({ page, request }) => {
  await page.goto('/#raw');
  await page.getByRole('button', { name: /新增菜谱/ }).click();
  const text = 'UI refinement acceptance test\nIngredients: potato 100g\nSteps: cook';
  await page.getByRole('textbox', { name: '新增菜谱原文' }).fill(text);
  await page.getByRole('button', { name: '提交菜谱', exact: true }).click();
  await expect(page.getByRole('dialog')).toBeHidden();
  const jobs = await (await request.get('/api/refinement/jobs')).json();
  const pending = jobs.find(job => job.state === 'pending' && job.recipe_id.startsWith('dish_user_'));
  expect(pending).toBeTruthy();
  const records = await (await request.get('/api/kb/records?layer=raw&recipe_id=' + pending.recipe_id)).json();
  expect(records.items[0].refinement_state).toBe('pending');
  await page.reload();
  await expect(page.getByRole('combobox', { name: '精细化状态' })).toBeVisible();
  await page.goto('/#dashboard');
  await expect(page.getByText('原始菜谱自动精细化进度', { exact: true })).toBeVisible();
  await page.screenshot({ path: 'docs/screenshots/refinement-dashboard.png', fullPage: true });
});

test('batch backfill is a dry-run until the user confirms scope', async ({ page, request }) => {
  const before = await (await request.get('/api/refinement/jobs')).json();
  await page.goto('/#raw');
  await page.getByRole('button', { name: '预览批量补齐' }).click();
  await expect(page.getByRole('dialog', { name: '核心业务菜谱补齐预览' })).toBeVisible();
  await expect(page.getByRole('button', { name: '确认范围并登记任务' })).toBeVisible();
  const after = await (await request.get('/api/refinement/jobs')).json();
  expect(after.length).toBe(before.length);
});
