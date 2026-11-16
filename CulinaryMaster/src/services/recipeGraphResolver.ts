export type RecipeGraphSource<T> = {
  name: string;
  standardizedName?: string;
  dishId?: string;
  data: T;
};

type RecipeIdentity = {
  id: string;
  name: string;
  sourceName?: string;
  externalDishId?: string;
};

export function cuisineTagValues(tags: unknown): string[] {
  if (!Array.isArray(tags)) return [];
  return tags
    .filter((tag: any) => String(tag?.dimension ?? '').trim() === '菜系')
    .map((tag: any) => String(tag?.value ?? '').trim())
    .filter(Boolean);
}

const comparableName = (name: string) => name
  .trim()
  .toLowerCase()
  .replace(/番茄/g, '西红柿')
  .replace(/[^a-z0-9\u4e00-\u9fff]+/g, '');

export function findRecipeGraphSource<T>(recipe: RecipeIdentity, sources: RecipeGraphSource<T>[]) {
  const namedSource = recipe.sourceName && sources.find(source => source.name === recipe.sourceName);
  if (namedSource) return namedSource;

  const recipeName = comparableName(recipe.name);
  return sources.find(source => recipeName === comparableName(source.name)
    || Boolean(source.standardizedName && recipeName === comparableName(source.standardizedName)));
}

export function resolveRecipeGraphDishId<T>(recipe: RecipeIdentity, sources: RecipeGraphSource<T>[]) {
  const explicitId = recipe.externalDishId?.trim();
  if (explicitId) return explicitId;
  return findRecipeGraphSource(recipe, sources)?.dishId?.trim() || recipe.id;
}
