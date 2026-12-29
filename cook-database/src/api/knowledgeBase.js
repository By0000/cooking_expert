import { request, query, segment } from './client.js';
export const records = params => request('/api/kb/records?' + query(params));
export const record = (key, signal) => request('/api/kb/records/' + segment(key), { signal });
export const impact = key => request('/api/kb/records/' + segment(key) + '/impact');
export const editRecord = (key, body) => request('/api/kb/records/' + segment(key), { method: 'PATCH', body });
export const archiveRecord = (item, reason) => request('/api/kb/records/' + segment(item.key) + '?' + query({ base_revision: item.revision, reason }), { method: 'DELETE' });
export const restoreRecord = key => request('/api/kb/records/' + segment(key) + '/restore', { method: 'POST' });
export async function allRecords(params) {
  const first = await records({ ...params, page: 1, page_size: 100 });
  const items = [...first.items];
  for (let page = 2; items.length < first.total; page++) {
    const next = await records({ ...params, page, page_size: 100 });
    if (!next.items.length) break;
    items.push(...next.items);
  }
  return { ...first, items };
}
