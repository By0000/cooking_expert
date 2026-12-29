export async function api(path, options = {}) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const detail = data.detail;
    const error = new Error(typeof detail === 'string' ? detail : detail?.message || '请求失败，请检查输入或稍后重试。');
    error.status = response.status;
    error.detail = detail;
    throw error;
  }
  return data;
}

export const postBody = data => ({ method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) });

export async function runJob(payload, { signal, onProgress = () => {}, path = '/api/jobs' } = {}) {
  const job = await api(path, { ...postBody(payload), signal });
  if (signal?.aborted) throw new DOMException('已停止等待', 'AbortError');
  return new Promise((resolve, reject) => {
    const source = new EventSource(`/api/jobs/${job.job_id}/events`);
    const finish = (callback, value) => {
      source.close(); window.clearTimeout(timer); signal?.removeEventListener('abort', abort); callback(value);
    };
    const abort = () => finish(reject, new DOMException('已停止等待', 'AbortError'));
    const timer = window.setTimeout(() => finish(reject, new Error('等待任务超时，请刷新菜谱或审核列表确认结果。')), 660000);
    signal?.addEventListener('abort', abort, { once: true });
    for (const type of ['progress','refined_saved']) source.addEventListener(type, event => {
      try { onProgress(JSON.parse(event.data)); } catch { finish(reject, new Error('任务进度格式错误，请刷新确认结果。')); }
    });
    source.addEventListener('complete', event => {
      try { finish(resolve, JSON.parse(event.data).result); } catch { finish(reject, new Error('任务结果无法读取。')); }
    });
    source.addEventListener('error', event => {
      let message = '任务连接中断，请刷新菜谱或审核列表，避免重复提交。';
      if (event.data) {
        try { message = JSON.parse(event.data).message || message; } catch { /* Keep the connection error fallback. */ }
      }
      finish(reject, new Error(message));
    });
  });
}
