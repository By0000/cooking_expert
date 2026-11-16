import axios from 'axios';
import type {
  ProcessRequest,
  SSEStartEvent,
  SSEProgressEvent,
  SSECompleteEvent,
  ParseRecipeResponse,
  PipelineResult,
  ApiResponse,
} from '../types';

// ==================== Recipe2Cooking API (port 5001) ====================

const r2cClient = axios.create({
  baseURL: '/api/r2c',
  timeout: 300000,
  headers: { 'Content-Type': 'application/json' },
});

export async function r2cHealthCheck() {
  const res = await r2cClient.get('/health');
  return res.data;
}

export function r2cStreamProcess(
  request: ProcessRequest,
  onStart: (event: SSEStartEvent) => void,
  onProgress: (event: SSEProgressEvent) => void,
  onComplete: (event: SSECompleteEvent) => void,
  onError: (error: string) => void,
): AbortController {
  const controller = new AbortController();

  fetch('/api/r2c/process', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        const text = await response.text();
        try {
          const err = JSON.parse(text);
          onError(err.message || err.error || `HTTP ${response.status}`);
        } catch {
          onError(`HTTP ${response.status}: ${text}`);
        }
        return;
      }

      const reader = response.body?.getReader();
      if (!reader) {
        onError('无法读取响应流');
        return;
      }

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';

        for (const part of parts) {
          if (!part.trim()) continue;
          let eventType = '';
          let dataStr = '';
          for (const line of part.split('\n')) {
            if (line.startsWith('event: ')) eventType = line.slice(7);
            else if (line.startsWith('data: ')) dataStr = line.slice(6);
          }
          if (!eventType || !dataStr) continue;

          try {
            const data = JSON.parse(dataStr);
            switch (eventType) {
              case 'start': onStart(data); break;
              case 'progress': onProgress(data); break;
              case 'complete': onComplete(data); break;
              case 'error': onError(data.message || '处理失败'); break;
            }
          } catch { /* ignore */ }
        }
      }

      if (buffer.trim()) {
        const lines = buffer.split('\n');
        let eventType = '';
        let dataStr = '';
        for (const line of lines) {
          if (line.startsWith('event: ')) eventType = line.slice(7);
          else if (line.startsWith('data: ')) dataStr = line.slice(6);
        }
        if (eventType && dataStr) {
          try {
            const data = JSON.parse(dataStr);
            if (eventType === 'complete') onComplete(data);
            else if (eventType === 'error') onError(data.message || '处理失败');
          } catch { /* ignore */ }
        }
      }
    })
    .catch((err) => {
      if (err.name !== 'AbortError') {
        onError(err.message || '网络请求失败');
      }
    });

  return controller;
}

// ==================== Cooking2DAG API (port 5002) ====================

export async function c2dParseRecipe(recipeText: string): Promise<ParseRecipeResponse> {
  const res = await fetch('/api/c2d/parse-recipe', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ recipe_text: recipeText }),
  });
  return res.json();
}

export async function c2dHealthCheck() {
  const res = await fetch('/api/c2d/health');
  return res.json();
}

// ==================== DAG2Instruction API (port 5003) ====================

const d2iBase = '/api/d2i/v1';

async function d2iRequest<T>(endpoint: string, options: RequestInit = {}): Promise<ApiResponse<T>> {
  const res = await fetch(`${d2iBase}${endpoint}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  });
  if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
  return res.json();
}

export async function d2iRunFullPipeline(
  rawDag: any,
  constraints: { M: number; K: Record<string, number> } = { M: 3, K: { '锅': 1, '铲子': 1, '刀': 1, '砧板': 1, '盆': 1 } },
): Promise<ApiResponse<PipelineResult>> {
  return d2iRequest('/pipeline/full', {
    method: 'POST',
    body: JSON.stringify({ raw_dag: rawDag, constraints, save: true }),
  });
}

export async function d2iHealthCheck() {
  return d2iRequest('/pipeline/health', { method: 'GET' });
}
