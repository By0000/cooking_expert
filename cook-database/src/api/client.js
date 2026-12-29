export class ApiError extends Error {
  constructor(message, status = 0, data = null) { super(message); this.name = 'ApiError'; this.status = status; this.data = data; }
}

export function query(params) {
  return new URLSearchParams(Object.entries(params).filter(([, value]) => value !== '' && value !== undefined && value !== null)).toString();
}

export async function request(path, { method = 'GET', body, signal } = {}) {
  let response;
  try {
    response = await fetch(path, { method, signal, headers: body === undefined ? {} : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('无法连接后端服务，请检查服务与代理配置。');
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail ?? data;
    const message = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map(x => `${x.loc?.join('.') || ''}: ${x.msg}`).join('；') : detail?.message || detail?.error || `请求失败（${response.status}）`;
    throw new ApiError(message, response.status, detail);
  }
  return data;
}

export const segment = value => encodeURIComponent(value);
