export const LAYERS = { raw: '原始菜谱', refined: '精细化菜谱', process: '标准工艺', device: '设备工艺' };
export const pretty = value => JSON.stringify(value, null, 2);
export function displayName(row) { return row?.name?.replace(/^dish_/, '') || row?.recipe_id || '未命名记录'; }
export const clone = value => structuredClone(value);
export function inputPayload(text, type) {
  if (!text.trim()) throw new Error('请输入菜谱内容。');
  if (new TextEncoder().encode(text).length > 2097152) throw new Error('内容超过 UTF-8 2 MiB 上限。');
  if (type === 'structured_json') {
    let value;
    try { value = JSON.parse(text); } catch { throw new Error('JSON 格式不正确，请检查后重试。'); }
    if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('结构化 JSON 必须为对象。');
    return value;
  }
  return text;
}
export function diffFields(before, after, prefix = '') {
  if (JSON.stringify(before) === JSON.stringify(after)) return [];
  if (!before || !after || typeof before !== 'object' || typeof after !== 'object' || Array.isArray(before) !== Array.isArray(after)) return [{ path: prefix || '$', before, after }];
  return [...new Set([...Object.keys(before), ...Object.keys(after)])].flatMap(key => diffFields(before[key], after[key], prefix ? `${prefix}.${key}` : key));
}
export function safeHistoryKey(layer, assetId, revision) { return encodeURIComponent(`${layer}|${assetId}|${revision}`); }
