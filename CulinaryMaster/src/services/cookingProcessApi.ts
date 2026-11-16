import { internalApi } from './internalApiClient';
import type { RefinedRecipePayload } from './internalApiClient';
export * from './internalApiClient';

export function runAutoRecipe(recipe: RefinedRecipePayload, signal?: AbortSignal) {
  return internalApi.runAutoRecipe(recipe, signal);
}

export function getAutoRecipeOutput(filename: string, signal?: AbortSignal) {
  return internalApi.getAutoRecipeOutput(filename, signal);
}

export function getRobotPreview(filename: string, signal?: AbortSignal) {
  return internalApi.getRobotPreview(filename, signal);
}

export function getDevicePreview(filename: string, deviceType: 'robot' | 'steam_roast', signal?: AbortSignal) {
  return internalApi.getDevicePreview(filename, deviceType, signal);
}

export function importAutoRecipeGraph(filename: string, signal?: AbortSignal) {
  return internalApi.importAutoRecipeGraph(filename, signal);
}

export function getLayeredGraphSvg(dishId: string, signal?: AbortSignal) {
  return internalApi.getLayeredGraphSvg(dishId, signal);
}

export function getGraphDishes(dishId: string, signal?: AbortSignal) {
  return internalApi.getGraphDishes(dishId, signal);
}

export function expandGraphNode(nodeId: string, signal?: AbortSignal) {
  return internalApi.expandGraphNode(nodeId, signal);
}

export type VideoRecipeParseRequest = { recipeId: string; video: File };
export type VideoRecipeParseResult = RefinedRecipePayload & { source: 'video'; confidence?: number };
export type VideoRecipeParser = (request: VideoRecipeParseRequest, signal?: AbortSignal) => Promise<VideoRecipeParseResult>;

// Reserved API contract: the video-to-simple-recipe Python endpoint is not connected yet.
export const parseVideoToRecipe: VideoRecipeParser = async ({ recipeId, video }, signal) => {
  return internalApi.parseVideoToRecipe(recipeId, video, signal);
};
