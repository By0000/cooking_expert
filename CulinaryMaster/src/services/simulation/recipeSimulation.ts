import { loadRecipes, saveRecipes } from '../recipeStore';
import { publishSimulationEvent } from './simulationEventBus';

const activeAnalyses = new Map<string, number[]>();
const completedAnalyses = new Set<string>();

export function startRecipeAnalysis(recipeId: string): boolean {
  if (activeAnalyses.has(recipeId) || completedAnalyses.has(recipeId)) return false;
  const recipe = loadRecipes().find(item => item.id === recipeId);
  if (!recipe) return false;
  const analysisTimers: number[] = [];
  activeAnalyses.set(recipeId, analysisTimers);
  saveRecipes(loadRecipes().map(item => item.id === recipeId ? { ...item, status: 'processing' } : item));
  publishSimulationEvent({
    domain: 'recipe', type: 'recipe.analysis-started', recipeId, recipeName: recipe.name,
    resourceId: recipeId, resourceName: recipe.name, phase: 'analysis',
    message: '开始分析菜谱：' + recipe.name,
  });
  analysisTimers.push(window.setTimeout(() => {
    if (!activeAnalyses.has(recipeId)) return;
    publishSimulationEvent({
      domain: 'recipe', type: 'recipe.analysis-recognized', recipeId, recipeName: recipe.name,
      resourceId: recipeId, resourceName: recipe.name, phase: 'recognized',
      message: '已识别食材与步骤：' + recipe.name,
    });
  }, 1800));
  analysisTimers.push(window.setTimeout(() => {
    const current = loadRecipes();
    if (current.some(item => item.id === recipeId)) {
      saveRecipes(current.map(item => item.id === recipeId ? { ...item, status: 'ready' } : item));
      publishSimulationEvent({
        domain: 'recipe', type: 'recipe.optimized', recipeId, recipeName: recipe.name,
        resourceId: recipeId, resourceName: recipe.name, phase: 'optimized',
        message: '菜谱优化完成：' + recipe.name,
      });
    }
    completedAnalyses.add(recipeId);
    activeAnalyses.delete(recipeId);
  }, 5000));
  return true;
}
