import { createInternalApiClient } from '../src/services/internalApiClient.ts';

const api = createInternalApiClient({
  pipelineBaseUrl: process.env.COOKING_PIPELINE_URL || 'http://127.0.0.1:8003',
  recipeBaseUrl: process.env.RECIPE_SERVICE_URL || 'http://127.0.0.1:5001',
  recipeProcessPath: '/api/process',
  timeoutMs: 8000,
});

const checks = [
  ['recipe refinement service', () => api.recipeHealth()],
  ['pipeline service', () => api.health()],
  ['pipeline dependencies', () => api.dependencyHealth()],
];
let failed = false;
for (const [label, check] of checks) {
  try {
    const result = await check();
    const status = typeof result.status === 'string' ? result.status : 'reachable';
    console.log(`OK ${label}: ${status}`);
    if (label === 'pipeline dependencies' && status === 'degraded') {
      console.warn('WARN pipeline dependencies report degraded; Neo4j-backed graph operations may fail.');
    }
  } catch (error) {
    failed = true;
    console.error(`FAIL ${label}: ${error instanceof Error ? error.message : String(error)}`);
  }
}
if (failed) process.exitCode = 1;
