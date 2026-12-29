import { request, query, segment } from './client.js';
export const recipes = params => request('/api/recipes?' + query(params || {}));
export const recipe = id => request('/api/recipes/' + segment(id));
export const assets = id => request('/api/recipes/' + segment(id) + '/assets');
export const createRecipe = body => request('/api/jobs', { method: 'POST', body });
export const editRecipe = (id, layer, body) => request('/api/recipes/' + segment(id) + '/' + layer, { method: 'POST', body });
export const deleteRecipe = (id, reason) => request('/api/recipes/' + segment(id) + '/soft-delete', { method: 'POST', body: { reason } });
export const restoreRecipe = id => request('/api/recipes/' + segment(id) + '/restore', { method: 'POST' });
export const job = id => request('/api/jobs/' + segment(id));
export const health = () => request('/api/health');
export const refinementSummary = () => request('/api/refinement/summary');
export const refinementHistory = id => request('/api/refinement/recipes/' + segment(id));
export const retryRefinement = id => request('/api/refinement/recipes/' + segment(id) + '/retry', { method: 'POST', body: {} });
export const scanRefinement = apply => request('/api/refinement/scan', { method: 'POST', body: { apply: Boolean(apply), confirm_scope: Boolean(apply) } });
export const saveManualRefinement = (id, value, base_revision, source_revision) => request('/api/refinement/recipes/' + segment(id) + '/manual', { method: 'POST', body: { value, base_revision, source_revision } });
export const adoptRefinement = (id, revision) => request('/api/refinement/recipes/' + segment(id) + '/adopt', { method: 'POST', body: { revision } });
export function readAsset(kind, assetId, revision) { return request(`/api/assets/${segment(kind)}/${segment(assetId)}?${query({ revision })}`); }
