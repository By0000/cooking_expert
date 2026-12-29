import { request } from './client.js';
import { readAsset } from './recipes.js';

export const graphRecords = params => request('/api/kb/graph-records?' + new URLSearchParams(params).toString());
export const graphVersions = assetId => request('/api/kb/graph-versions?' + new URLSearchParams({ asset_id: assetId }).toString());
export const readGraphAsset = source => readAsset(source.kind, source.asset_id, source.revision);
