/** A normalized ingredient shared by recipe, graph, and process modules. */
export interface RecipeIngredient {
  name: string;
  amount: number | string;
  unit: string;
  category: string;
}

export type RecipeStatus = 'draft' | 'processing' | 'ready' | 'archived' | 'error';

export interface Recipe {
  id: string;
  name: string;
  category: string;
  ingredients: RecipeIngredient[];
  steps: string[];
  refinedSteps: string[];
  status: RecipeStatus;
  createdTime: string;
}
