import assert from 'node:assert/strict';
import { cuisineTagValues, findRecipeGraphSource, resolveRecipeGraphDishId } from '../src/services/recipeGraphResolver.ts';
import { readRecipeFile } from '../src/services/recipeFileImport.ts';

const tomatoGraph = { name: '西红柿炒鸡蛋', standardizedName: '西红柿炒鸡蛋', dishId: 'dish_西红柿炒鸡蛋', data: { phases: 3 } };
const sources = [tomatoGraph];

const cases = [
  ['番茄别名可以匹配西红柿样本图谱', () => {
    assert.equal(resolveRecipeGraphDishId({ id: 'recipe-番茄炒鸡蛋-1', name: '番茄炒鸡蛋' }, sources), 'dish_西红柿炒鸡蛋');
    assert.equal(findRecipeGraphSource({ id: 'recipe-番茄炒鸡蛋-1', name: '番茄炒鸡蛋' }, sources)?.data.phases, 3);
  }],
  ['精确菜名可以匹配样本图谱', () => {
    assert.equal(resolveRecipeGraphDishId({ id: 'recipe-西红柿炒鸡蛋-1', name: '西红柿炒鸡蛋' }, sources), 'dish_西红柿炒鸡蛋');
  }],
  ['JSON 导入的显式图谱 ID 优先于菜名匹配', () => {
    assert.equal(resolveRecipeGraphDishId({ id: 'recipe-copy-1', name: '西红柿炒鸡蛋', externalDishId: 'dish_custom' }, sources), 'dish_custom');
  }],
  ['没有匹配图谱时回退到本地菜谱 ID', () => {
    assert.equal(resolveRecipeGraphDishId({ id: 'recipe-麻婆豆腐-1', name: '麻婆豆腐' }, sources), 'recipe-麻婆豆腐-1');
  }],
  ['只提取 L1 菜系标签，不把口味和技法作为菜系分类', () => {
    assert.deepEqual(cuisineTagValues([
      { dimension: '菜系', value: '川菜' },
      { dimension: '口味', value: '咸鲜' },
      { dimension: '菜系', value: '川菜' },
      { dimension: '技法', value: '炒' },
    ]), ['川菜', '川菜']);
  }],
  ['JSON 导入会保留嵌套 dish_id', async () => {
    const file = new File([JSON.stringify({
      dish: { dish_id: 'dish_imported', name: '测试菜' },
      ingredients: [{ name: '鸡蛋', amount: 2, unit: '个' }],
      steps: ['打散鸡蛋'],
    })], '测试菜.json', { type: 'application/json' });
    const imported = await readRecipeFile(file);
    assert.equal(imported.dishId, 'dish_imported');
  }],
];

for (const [name, run] of cases) {
  await run();
  console.log(`PASS ${name}`);
}

console.log(`${cases.length} recipe graph resolver checks passed`);
