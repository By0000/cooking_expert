import type { Recipe, Entity, Relationship, RawDAG } from '../types';

/** 将结构化 Recipe 转换为 cooking2dag 需要的纯文本格式 */
export function recipeToText(recipe: Recipe): string {
  let text = `菜名：${recipe.name}\n`;
  text += `食材：${recipe.ingredients.join('、')}\n`;
  text += '步骤：\n';
  recipe.steps.forEach((step, i) => {
    text += `${i + 1}. ${step}\n`;
  });
  return text;
}

/** 将 cooking2dag 输出的 entities/relationships 转换为 dag2instruction 的 raw_dag_v1 格式 */
export function toRawDag(
  entities: Entity[],
  relationships: Relationship[],
  recipeName: string,
  recipeId: number = 0,
): RawDAG {
  return {
    schema_version: 'raw_dag_v1',
    recipe_id: recipeId,
    recipe_name: recipeName,
    entities,
    relationships,
  };
}

/** 将 Recipe 格式化为 Markdown */
export function formatRecipeMarkdown(recipe: Recipe | null): string {
  if (!recipe) return '无数据';
  let md = `**菜谱名称：** ${recipe.name}\n\n`;
  if (recipe.ingredients.length > 0) {
    md += '**食材：**\n';
    recipe.ingredients.forEach((ing, i) => { md += `${i + 1}. ${ing}\n`; });
    md += '\n';
  }
  if (recipe.steps.length > 0) {
    md += '**烹饪步骤：**\n';
    recipe.steps.forEach((step, i) => { md += `${i + 1}. ${step}\n`; });
  }
  return md;
}
