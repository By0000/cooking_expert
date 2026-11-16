import { pipelineRecipes } from '../mock/pipeline';
import type { Recipe, RecipeIngredient, RecipeStatus } from '../models/recipe';
import { publishSimulationEvent, publishSimulationRefresh } from './simulation/simulationEventBus';
import { cuisineTagValues, findRecipeGraphSource, resolveRecipeGraphDishId } from './recipeGraphResolver';

export type StoredRecipe = Recipe & {
  sourceName?: string;
  image?: string;
  refinedIngredients?: string[];
  refinedRecipeName?: string;
  refinedRecipeReady?: boolean;
  externalDishId?: string;
  externalOutputFilename?: string;
  graphCuisineTags?: string[];
};

const STORAGE_KEY = 'culinary-master:recipes:v1';

const toIngredients = (value: unknown): RecipeIngredient[] => Array.isArray(value)
  ? value.map((item: any) => ({
      name: String(item?.name ?? item ?? ''),
      amount: item?.amount ?? '',
      unit: String(item?.unit ?? ''),
      category: String(item?.category ?? 'ingredient'),
    })).filter(item => item.name)
  : [];

const toSteps = (value: unknown): string[] => Array.isArray(value) ? value.map(String).filter(Boolean) : [];

const toIngredientText = (value: unknown): string[] => Array.isArray(value)
  ? value.map((item: any) => typeof item === 'string'
    ? item
    : [item?.name, item?.amount == null ? '' : `${item.amount}${item.unit ?? ''}`].filter(Boolean).join(' ')).filter(Boolean)
  : [];

export function makeRecipeId(name: string, index = 0) {
  const normalized = name.trim().toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]+/g, '-').replace(/^-|-$/g, '');
  return `recipe-${normalized || 'untitled'}-${index + 1}`;
}

export function seedRecipes(): StoredRecipe[] {
  return Object.entries(pipelineRecipes).map(([name, data], index) => ({
    id: String(data.standardized?.dish_id ?? makeRecipeId(name, index)),
    name,
    category: String(data.category ?? '未分类'),
    ingredients: toIngredients(data.standardized?.ingredients),
    steps: toSteps(data.standardized?.steps),
    refinedSteps: toSteps(data.refined?.steps),
    refinedIngredients: toIngredientText(data.refined?.ingredients),
    refinedRecipeName: String(data.refined?.name ?? name),
    refinedRecipeReady: true,
    status: 'ready' as RecipeStatus,
    createdTime: '2026-09-17T00:00:00.000Z',
    sourceName: name,
    image: name === '宫保鸡丁' ? '/images/dishes/kung-pao-chicken.png' : name === '西红柿炒鸡蛋' ? '/images/dishes/tomato-eggs.png' : undefined,
  }));
}

const graphSources = Object.entries(pipelineRecipes).map(([name, data]) => ({
  name,
  standardizedName: String(data.standardized?.name ?? ''),
  dishId: String(data.graph?.dish?.dish_id ?? data.standardized?.dish_id ?? ''),
  data,
}));

/** Uses imported IDs when present, otherwise links browser imports to known sample graphs by name. */
export function recipeGraphDishId(recipe: Pick<StoredRecipe, 'id' | 'name' | 'sourceName' | 'externalDishId'>): string {
  return resolveRecipeGraphDishId(recipe, graphSources);
}

export function recipeGraphSource(recipe: Pick<StoredRecipe, 'id' | 'name' | 'sourceName' | 'externalDishId'>) {
  return findRecipeGraphSource(recipe, graphSources)?.data;
}

export function recipeCuisineTags(recipe: Pick<StoredRecipe, 'id' | 'name' | 'sourceName' | 'externalDishId' | 'graphCuisineTags' | 'category'>): string[] {
  const graphTags = Array.isArray(recipe.graphCuisineTags)
    ? recipe.graphCuisineTags.map(tag => String(tag).trim()).filter(Boolean)
    : cuisineTagValues(recipeGraphSource(recipe)?.graph?.tags);
  if (graphTags.length) return graphTags;

  // Fall back to the recipe category so uploaded recipes are included in cuisine filters.
  const category = String((recipe as { category?: unknown }).category ?? '').trim();
  if (!category || category === '未分类') return [];
  const primary = category.split(/[·•/／\s]+/)[0].trim();
  return primary ? [primary] : [];
}

export function loadRecipes(): StoredRecipe[] {
  if (typeof window === 'undefined') return seedRecipes();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return seedRecipes();
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return seedRecipes();
    const seeds = new Map(seedRecipes().map(recipe => [recipe.id, recipe]));
    return parsed.map((value: StoredRecipe) => {
      const seed = seeds.get(value.id);
      return {
        ...value,
        refinedIngredients: value.refinedIngredients ?? seed?.refinedIngredients,
        refinedRecipeName: value.refinedRecipeName ?? seed?.refinedRecipeName,
        refinedRecipeReady: value.refinedRecipeReady ?? seed?.refinedRecipeReady ?? false,
      };
    });
  } catch {
    return seedRecipes();
  }
}

export function saveRecipes(recipes: StoredRecipe[]) {
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(recipes));
    publishSimulationRefresh();
  }
}

export function saveRefinedSteps(recipeId: string, refinedSteps: string[]): boolean {
  const recipes = loadRecipes();
  if (!recipes.some(recipe => recipe.id === recipeId)) return false;
  const recipe = recipes.find(item => item.id === recipeId);
  saveRecipes(recipes.map(item => item.id === recipeId ? { ...item, refinedSteps: [...refinedSteps] } : item));
  publishSimulationEvent({
    domain: 'recipe', type: 'recipe.refined-saved', recipeId, recipeName: recipe?.name,
    resourceId: recipeId, resourceName: recipe?.name, phase: 'saved', progress: 100,
    message: '精细化步骤已保存：' + (recipe?.name ?? '菜谱'),
  });
  return true;
}

export function saveRefinedRecipe(recipeId: string, refined: { name: string; ingredients: string[]; steps: string[] }): boolean {
  const recipes = loadRecipes();
  const recipe = recipes.find(item => item.id === recipeId);
  if (!recipe) return false;
  saveRecipes(recipes.map(item => item.id === recipeId ? {
    ...item,
    refinedRecipeName: refined.name.trim() || item.name,
    refinedIngredients: [...refined.ingredients],
    refinedSteps: [...refined.steps],
    refinedRecipeReady: true,
  } : item));
  publishSimulationEvent({
    domain: 'recipe', type: 'recipe.refined-saved', recipeId, recipeName: recipe.name,
    resourceId: recipeId, resourceName: recipe.name, phase: 'saved', progress: 100,
    message: '精细化菜谱已保存：' + recipe.name,
  });
  return true;
}

export function saveExternalPipelineMetadata(recipeId: string, metadata: { dishId?: string; outputFilename?: string; cuisineTags?: string[]; category?: string }): boolean {
  const recipes = loadRecipes();
  if (!recipes.some(recipe => recipe.id === recipeId)) return false;
  saveRecipes(recipes.map(item => item.id === recipeId ? {
    ...item,
    externalDishId: metadata.dishId ?? item.externalDishId,
    externalOutputFilename: metadata.outputFilename ?? item.externalOutputFilename,
    graphCuisineTags: metadata.cuisineTags === undefined ? item.graphCuisineTags : [...metadata.cuisineTags],
    category: metadata.category === undefined ? item.category : metadata.category,
  } : item));
  return true;
}

export function resetRecipes() {
  const recipes = seedRecipes();
  saveRecipes(recipes);
  return recipes;
}

export function recipeFromForm(input: { name: string; category: string; ingredients: RecipeIngredient[]; steps: string[]; externalDishId?: string }, existing?: StoredRecipe): StoredRecipe {
  const unchanged = existing?.name === input.name.trim()
    && existing.category === (input.category.trim() || '未分类')
    && JSON.stringify(existing.ingredients) === JSON.stringify(input.ingredients)
    && JSON.stringify(existing.steps) === JSON.stringify(input.steps);
  return {
    id: existing?.id ?? makeRecipeId(input.name, Date.now()),
    name: input.name.trim(),
    category: input.category.trim() || '未分类',
    ingredients: input.ingredients,
    steps: input.steps,
    refinedSteps: unchanged ? existing?.refinedSteps ?? input.steps : input.steps,
    refinedIngredients: unchanged ? existing?.refinedIngredients : undefined,
    refinedRecipeName: unchanged ? existing?.refinedRecipeName : undefined,
    refinedRecipeReady: unchanged ? existing?.refinedRecipeReady : false,
    externalDishId: input.externalDishId?.trim() || (unchanged ? existing?.externalDishId : undefined),
    externalOutputFilename: unchanged ? existing?.externalOutputFilename : undefined,
    graphCuisineTags: unchanged ? existing?.graphCuisineTags : undefined,
    status: existing?.status ?? 'draft',
    createdTime: existing?.createdTime ?? new Date().toISOString(),
    sourceName: existing?.sourceName,
    image: existing?.image,
  };
}

export const recipeStoreKey = STORAGE_KEY;
