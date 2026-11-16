import { createInternalApiClient, type RefinedRecipePayload, type RefinementProgress } from './internalApiClient';

export type RefinementRecipe = RefinedRecipePayload;

export type RefinementStage = RefinementProgress['stage'];

export interface RefinementCallbacks {
  onStart?: (event: { totalSteps: number; recipeName: string }) => void;
  onProgress?: (event: RefinementProgress) => void;
}

export interface RefineRecipeOptions extends RefinementCallbacks {
  signal?: AbortSignal;
  modelType?: string;
  modelName?: string;
  temperature?: number;
}

/** Calls cooking-process Stage 1 and resolves when its SSE complete event arrives. */
export async function refineRecipe(
  recipe: RefinementRecipe,
  options: RefineRecipeOptions = {},
): Promise<RefinementRecipe> {
  const api = createInternalApiClient({
    recipeProcessPath: import.meta.env.VITE_RECIPE_REFINEMENT_URL || '/api/r2c/process',
    onStart: options.onStart,
    onProgress: options.onProgress,
    modelType: options.modelType,
    modelName: options.modelName,
    temperature: options.temperature,
  });
  return api.refineRecipe(recipe, options.signal);
}

