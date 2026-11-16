import type { RecipeIngredient } from '../models/recipe';

export interface ImportedRecipeFile {
  name: string;
  category: string;
  ingredients: RecipeIngredient[];
  steps: string[];
  dishId?: string;
}

type JsonRecord = Record<string, unknown>;

function asRecord(value: unknown): JsonRecord | null {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
    ? value as JsonRecord
    : null;
}

function firstValue(record: JsonRecord, keys: string[]): unknown {
  for (const key of keys) {
    if (record[key] !== undefined && record[key] !== null) return record[key];
  }
  return undefined;
}

function listValue(value: unknown): unknown[] {
  if (Array.isArray(value)) return value;
  if (typeof value === 'string') return value.split(/\r?\n/).map(item => item.trim()).filter(Boolean);
  return [];
}

function itemText(value: unknown): string {
  if (typeof value === 'string' || typeof value === 'number') return String(value).trim();
  const item = asRecord(value);
  if (!item) return '';
  return String(firstValue(item, ['description', 'instruction', 'content', 'text', 'action', 'step', 'name']) ?? '').trim();
}

function normalizeIngredient(value: unknown): RecipeIngredient | null {
  const item = asRecord(value);
  if (!item) {
    const text = itemText(value);
    return text ? parseIngredientText(text) : null;
  }

  const name = String(firstValue(item, ['name', 'ingredient', 'material', 'text']) ?? '').trim();
  if (!name) return null;
  return {
    name,
    amount: (firstValue(item, ['amount', 'quantity', 'value']) as number | string | undefined) ?? '',
    unit: String(firstValue(item, ['unit', 'measure']) ?? ''),
    category: String(firstValue(item, ['category', 'type']) ?? 'ingredient'),
  };
}

function parseIngredientText(text: string): RecipeIngredient {
  const amountFirst = text.match(/^(\d+(?:\.\d+)?)\s*([^\s\d]+)\s+(.+)$/);
  if (amountFirst) {
    return { name: amountFirst[3].trim(), amount: amountFirst[1], unit: amountFirst[2], category: 'ingredient' };
  }

  const amountLast = text.match(/^(.+?)\s+(\d+(?:\.\d+)?)\s*([^\s\d]*)$/);
  if (amountLast) {
    return { name: amountLast[1].trim(), amount: amountLast[2], unit: amountLast[3], category: 'ingredient' };
  }

  return { name: text.trim(), amount: '', unit: '', category: 'ingredient' };
}

function stripListMarker(line: string): string {
  return line.replace(/^\s*(?:(?:[-*•·])\s*|(?:\d+[.、)]\s*))/, '').trim();
}

function parseJson(text: string, fallbackName: string): ImportedRecipeFile {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text.replace(/^\uFEFF/, ''));
  } catch {
    throw new Error('JSON 文件格式无效，请检查文件内容。');
  }

  const outer = asRecord(parsed);
  if (!outer) throw new Error('JSON 顶层需要是菜谱对象。');
  const record = asRecord(outer.recipe) ?? asRecord(outer.simple_recipe) ?? asRecord(outer.standardized) ?? asRecord(outer.refined) ?? asRecord(outer.final_json) ?? asRecord(outer.data) ?? outer;
  const rawName = firstValue(record, ['name', 'dish_name', 'recipe_name', 'title', '菜名', '菜谱名称']);
  const rawCategory = firstValue(record, ['category', 'recipe_type', '菜系', '分类']);
  const rawIngredients = firstValue(record, ['ingredients', 'recipeIngredient', 'materials', '原料', '食材', '食材清单']);
  const rawSteps = firstValue(record, ['steps', 'recipeInstructions', 'instructions', 'cooking_steps', 'method', '做法', '烹饪步骤', '步骤']);
  const dish = asRecord(record.dish) ?? asRecord(outer.dish);
  const rawDishId = firstValue(record, ['dish_id', 'dishId', 'graph_dish_id'])
    ?? firstValue(outer, ['dish_id', 'dishId', 'graph_dish_id'])
    ?? (dish ? firstValue(dish, ['dish_id', 'dishId', 'id']) : undefined);

  const ingredients = listValue(rawIngredients).map(normalizeIngredient).filter((item): item is RecipeIngredient => item !== null);
  const steps = listValue(rawSteps).map(itemText).filter(Boolean);
  if (!ingredients.length && !steps.length) throw new Error('JSON 中没有找到食材或烹饪步骤字段。');

  return {
    name: String(rawName ?? fallbackName).trim() || fallbackName,
    category: String(rawCategory ?? '').trim(),
    ingredients,
    steps,
    dishId: String(rawDishId ?? '').trim() || undefined,
  };
}

function parseText(text: string, fallbackName: string): ImportedRecipeFile {
  const ingredients: RecipeIngredient[] = [];
  const steps: string[] = [];
  let name = '';
  let category = '';
  let section: 'ingredients' | 'steps' | '' = '';

  for (const rawLine of text.replace(/^\uFEFF/, '').split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line) continue;

    const nameMatch = line.match(/^(?:菜谱名称|菜名|名称|name|title)\s*[:：]\s*(.+)$/i);
    if (nameMatch) { name = nameMatch[1].trim(); section = ''; continue; }
    const categoryMatch = line.match(/^(?:分类|菜系|category)\s*[:：]\s*(.+)$/i);
    if (categoryMatch) { category = categoryMatch[1].trim(); section = ''; continue; }

    const separator = line.search(/[:：]/);
    const heading = (separator >= 0 ? line.slice(0, separator) : line).replace(/^[#>*\s]+/, '').trim();
    const ingredientHeading = /^(?:食材|食材清单|原料|配料|ingredients|materials)$/i.test(heading);
    const stepHeading = /^(?:烹饪步骤|制作步骤|操作步骤|步骤|做法|烹饪方法|instructions|directions|method)$/i.test(heading);
    if (ingredientHeading || stepHeading) {
      section = ingredientHeading ? 'ingredients' : 'steps';
      const inline = separator >= 0 ? line.slice(separator + 1).trim() : '';
      if (inline) {
        if (section === 'ingredients') {
          inline.split(/[,，、;；]/).map(stripListMarker).filter(Boolean).forEach(item => ingredients.push(parseIngredientText(item)));
        } else {
          steps.push(inline);
        }
      }
      continue;
    }

    if (!name && !section && /^#\s*\S/.test(rawLine)) {
      name = rawLine.replace(/^#+\s*/, '').trim();
      continue;
    }
    if (!name && !section && ingredients.length === 0 && steps.length === 0 && !/[:：]/.test(line)) {
      name = line;
      continue;
    }

    const item = stripListMarker(line);
    if (section === 'ingredients' && item) ingredients.push(parseIngredientText(item));
    else if (section === 'steps' && item) steps.push(item);
  }

  if (!ingredients.length && !steps.length) {
    throw new Error('TXT 文件未识别到菜谱内容，请使用“菜名/食材/步骤”分段格式。');
  }
  return { name: name || fallbackName, category, ingredients, steps };
}

/** Parses the supported simple recipe formats without uploading file contents to a server. */
export async function readRecipeFile(file: File): Promise<ImportedRecipeFile> {
  if (file.size > 2 * 1024 * 1024) throw new Error('菜谱文件不能超过 2 MB。');
  const extension = file.name.split('.').pop()?.toLowerCase();
  if (extension !== 'json' && extension !== 'txt') throw new Error('暂时只支持 .json 和 .txt 菜谱文件。');

  const fallbackName = file.name.replace(/\.(json|txt)$/i, '').trim() || '未命名菜谱';
  const text = await file.text();
  return extension === 'json' ? parseJson(text, fallbackName) : parseText(text, fallbackName);
}

export function formatIngredientForEditor(ingredient: RecipeIngredient): string {
  return [ingredient.name, ingredient.amount, ingredient.unit].filter(value => value !== '').join(' ').trim();
}
