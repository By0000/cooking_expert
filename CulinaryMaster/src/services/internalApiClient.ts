/**
 * Framework-independent client for the cooking-process HTTP services.
 *
 * The React application uses the same client as external integrations. Keep
 * credentials and service URLs outside of recipe payloads; they belong in the
 * caller's server-side configuration.
 */

export type RefinedRecipePayload = {
  name: string;
  ingredients: string[];
  steps: string[];
};

export type AutoRecipeOutput = {
  dish?: { dish_id?: string; name?: string };
  ingredients?: Array<Record<string, unknown>>;
  tags?: Array<Record<string, unknown>>;
  phases?: Array<Record<string, unknown>>;
  abstracts?: Record<string, Array<Record<string, unknown>>>;
  steps?: Record<string, Array<Record<string, unknown>>>;
};

export type AutoRecipeRunResult = {
  status: 'ok' | 'pending_review' | 'failed';
  dish_id?: string;
  output_filename?: string;
  final_json?: AutoRecipeOutput;
  review_filename?: string;
  issues?: Array<{ message?: string; severity?: string; [key: string]: unknown }>;
  stage?: string;
  failed_filename?: string;
  failure?: { error_message?: string; [key: string]: unknown };
  message?: string;
};

export type RobotPreview = {
  device_type?: 'robot';
  filename: string;
  dish?: { dish_id?: string; name?: string };
  calls: string[];
  warnings: string[];
  text: string;
};

export type MideaWorkflowStep = {
  step_id: string;
  action: 'PREHEAT' | 'COOK' | 'OPERATOR_CONFIRM';
  executor: 'DEVICE' | 'HUMAN' | 'SYSTEM';
  instruction: string;
  parameters: { mode?: string | null; temperature_c?: number | null; duration_seconds?: number | null; note?: string };
  requires_confirmation: boolean;
  preconditions?: string[];
  completion_condition?: string;
  source_step_numbers?: number[];
};

export type DevicePreview = {
  filename: string;
  device_type: 'robot' | 'steam_roast';
  dish?: { dish_id?: string; name?: string };
  calls?: string[];
  workflow_steps?: MideaWorkflowStep[];
  warnings: string[];
  text: string;
};

export type GraphElement = {
  data: {
    id?: string;
    label?: string;
    type?: string;
    layer?: string;
    source?: string;
    target?: string;
    relation?: string;
    actions?: string;
    category?: string;
    ord?: number;
  };
};

export type GraphExpansion = { nodes: GraphElement[]; edges: GraphElement[] };

export type GraphImportResult = {
  dish_id?: string;
  name?: string;
  phases?: number;
  abstracts?: number;
  steps?: number;
  skipped_abstract_groups?: string[];
};

export type VideoRecipeParseResult = RefinedRecipePayload & { source: 'video'; confidence?: number };

export type RefinementStage = 'formatting' | 'classifying' | 'predicting' | 'step_complete';

export type RefinementProgress = {
  stage: RefinementStage;
  stepIndex?: number;
  totalSteps?: number;
  stepDescription?: string;
  taskCategory?: string[];
  completedStep?: string;
  currentSteps?: string[];
};

export type RefinementCallbacks = {
  onStart?: (event: { totalSteps: number; recipeName: string }) => void;
  onProgress?: (event: RefinementProgress) => void;
  modelName?: string;
  modelType?: string;
  temperature?: number;
};

export type InternalApiClientOptions = RefinementCallbacks & {
  /** Base URL of the 8003 cooking/pipeline service. Empty means same origin. */
  pipelineBaseUrl?: string;
  /** Base URL of the 5001 recipe refinement service. Empty means same origin. */
  recipeBaseUrl?: string;
  /** Proxy path used by the app; direct 5001 callers normally use /api/process. */
  recipeProcessPath?: string;
  /** Optional bearer token. Never put this in a recipe or browser local storage. */
  authToken?: string;
  timeoutMs?: number;
  modelName?: string;
  temperature?: number;
  fetcher?: typeof fetch;
};

export class InternalApiError extends Error {
  readonly status: number;
  readonly path: string;
  readonly details: unknown;

  constructor(message: string, status: number, path: string, details?: unknown) {
    super(message);
    this.name = 'InternalApiError';
    this.status = status;
    this.path = path;
    this.details = details;
  }
}

type RequestOptions = RequestInit & { base: 'pipeline' | 'recipe' };

function serviceUrl(baseUrl: string | undefined, path: string) {
  const base = (baseUrl ?? '').replace(/\/$/, '');
  return `${base}${path}`;
}

function requiredText(value: string, field: string) {
  if (typeof value !== 'string' || !value.trim()) throw new TypeError(`${field} 不能为空`);
  return value.trim();
}

function validateRecipe(recipe: RefinedRecipePayload) {
  requiredText(recipe.name, 'name');
  if (!Array.isArray(recipe.ingredients) || !recipe.ingredients.length || recipe.ingredients.some(item => !String(item).trim())) {
    throw new TypeError('ingredients 必须是非空字符串数组');
  }
  if (!Array.isArray(recipe.steps) || !recipe.steps.length || recipe.steps.some(item => !String(item).trim())) {
    throw new TypeError('steps 必须是非空字符串数组');
  }
}

function composeSignal(signal: AbortSignal | null | undefined, timeoutMs: number | undefined) {
  if (!timeoutMs || timeoutMs <= 0) return { signal, cancel: () => undefined };
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new Error('request timeout')), timeoutMs);
  const abort = () => controller.abort(signal?.reason);
  if (signal?.aborted) abort();
  else signal?.addEventListener('abort', abort, { once: true });
  return {
    signal: controller.signal,
    cancel: () => {
      clearTimeout(timer);
      signal?.removeEventListener('abort', abort);
    },
  };
}

function parseSseEvent(block: string): { type: string; data: unknown } | null {
  let type = '';
  let data = '';
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith('event:')) type = line.slice(6).trim();
    else if (line.startsWith('data:')) data += line.slice(5).trim();
  }
  if (!type || !data) return null;
  try {
    return { type, data: JSON.parse(data) };
  } catch {
    throw new Error('菜谱细化服务返回了无法解析的 SSE 事件');
  }
}

export function createInternalApiClient(options: InternalApiClientOptions = {}) {
  const pipelineBaseUrl = options.pipelineBaseUrl;
  const recipeBaseUrl = options.recipeBaseUrl;
  const recipeProcessPath = options.recipeProcessPath ?? '/api/r2c/process';
  const timeoutMs = options.timeoutMs ?? 120_000;
  const fetcher = options.fetcher ?? globalThis.fetch?.bind(globalThis);
  if (!fetcher) throw new Error('当前运行环境没有提供 fetch，请在 Node 18+ 或调用方注入 fetcher');

  async function requestJson<T>(path: string, request: RequestOptions): Promise<T> {
    const { base, signal, ...init } = request;
    const composed = composeSignal(signal, timeoutMs);
    const url = serviceUrl(base === 'recipe' ? recipeBaseUrl : pipelineBaseUrl, path);
    const headers = new Headers(init.headers);
    if (options.authToken) headers.set('Authorization', `Bearer ${options.authToken}`);
    let response: Response;
    try {
      response = await fetcher(url, { ...init, headers, signal: composed.signal });
    } catch (error) {
      composed.cancel();
      if ((error as Error)?.name === 'AbortError') throw error;
      throw new Error(`无法连接内部接口：${url}`);
    }
    try {
      const contentType = response.headers.get('content-type') ?? '';
      let payload: unknown;
      if (contentType.includes('application/json')) payload = await response.json();
      else {
        const body = await response.text();
        payload = body ? { detail: body.slice(0, 500) } : undefined;
      }
      if (!response.ok) {
        const data = payload && typeof payload === 'object' ? payload as Record<string, unknown> : {};
        throw new InternalApiError(String(data.detail ?? data.message ?? data.error ?? `内部接口请求失败（HTTP ${response.status}）`), response.status, path, payload);
      }
      if (!payload || typeof payload !== 'object') throw new InternalApiError('内部接口返回了无效响应', response.status, path, payload);
      return payload as T;
    } finally {
      composed.cancel();
    }
  }

  async function refineRecipe(recipe: RefinedRecipePayload, signal?: AbortSignal): Promise<RefinedRecipePayload> {
    validateRecipe(recipe);
    const composed = composeSignal(signal, timeoutMs);
    const url = serviceUrl(recipeBaseUrl, recipeProcessPath);
    const headers = new Headers({ 'Content-Type': 'application/json', Accept: 'text/event-stream' });
    if (options.authToken) headers.set('Authorization', `Bearer ${options.authToken}`);
    let response: Response;
    try {
      response = await fetcher(url, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          recipe,
          model_type: options.modelType,
          model_name: options.modelName,
          temperature: options.temperature ?? 0.7,
        }),
        signal: composed.signal,
      });
    } catch (error) {
      composed.cancel();
      if ((error as Error)?.name === 'AbortError') throw error;
      throw new Error(`无法连接菜谱细化服务：${url}`);
    }
    if (!response.ok) {
      composed.cancel();
      let details: unknown;
      try {
        details = await response.json();
      } catch {
        details = undefined;
      }
      const data = details && typeof details === 'object' ? details as Record<string, unknown> : {};
      throw new InternalApiError(String(data.message ?? data.error ?? data.detail ?? `菜谱细化接口请求失败（HTTP ${response.status}）`), response.status, recipeProcessPath, details);
    }
    if (!response.body) {
      composed.cancel();
      throw new Error('菜谱细化服务没有返回数据流');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let result: RefinedRecipePayload | undefined;
    const consume = (block: string) => {
      const event = parseSseEvent(block);
      if (!event) return;
      if (event.type === 'start') {
        const data = event.data as { total_steps?: number; recipe_name?: string };
        options.onStart?.({ totalSteps: Number(data.total_steps ?? recipe.steps.length), recipeName: String(data.recipe_name ?? recipe.name) });
      } else if (event.type === 'progress') options.onProgress?.(event.data as RefinementProgress);
      else if (event.type === 'complete') {
        const data = event.data as Partial<RefinedRecipePayload>;
        result = {
          name: String(data.name ?? recipe.name),
          ingredients: Array.isArray(data.ingredients) ? data.ingredients.map(String) : recipe.ingredients,
          steps: Array.isArray(data.steps) ? data.steps.map(String) : recipe.steps,
        };
      } else if (event.type === 'error') {
        const data = event.data as { message?: unknown };
        throw new Error(String(data?.message ?? '菜谱细化失败'));
      }
    };
    try {
      while (true) {
        const { done, value } = await reader.read();
        buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
        const blocks = buffer.split(/\r?\n\r?\n/);
        buffer = blocks.pop() ?? '';
        blocks.forEach(consume);
        if (done) break;
      }
      if (buffer.trim()) consume(buffer);
      if (!result) throw new Error('菜谱细化服务未返回 complete 结果');
      return result;
    } finally {
      composed.cancel();
      reader.releaseLock();
    }
  }

  const client = {
    refineRecipe,
    runAutoRecipe(recipe: RefinedRecipePayload, signal?: AbortSignal) {
      validateRecipe(recipe);
      return requestJson<AutoRecipeRunResult>('/api/auto-recipe/run', {
        base: 'pipeline', method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: 'content', input_type: 'structured_json', content: recipe }), signal,
      });
    },
    getAutoRecipeOutput(filename: string, signal?: AbortSignal) {
      return requestJson<AutoRecipeOutput>(`/api/auto-recipe/outputs/${encodeURIComponent(requiredText(filename, 'filename'))}`, { base: 'pipeline', signal });
    },
    getRobotPreview(filename: string, signal?: AbortSignal) {
      return requestJson<RobotPreview>('/api/auto-recipe/robot-preview', {
        base: 'pipeline', method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename: requiredText(filename, 'filename') }), signal,
      });
    },
    getDevicePreview(filename: string, deviceType: 'robot' | 'steam_roast', signal?: AbortSignal) {
      return requestJson<DevicePreview>('/api/auto-recipe/device-preview', {
        base: 'pipeline', method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename: requiredText(filename, 'filename'), device_type: deviceType }), signal,
      });
    },
    importAutoRecipeGraph(filename: string, signal?: AbortSignal) {
      return requestJson<GraphImportResult>('/api/auto-recipe/import-graph', {
        base: 'pipeline', method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename: requiredText(filename, 'filename') }), signal,
      });
    },
    getLayeredGraphSvg(dishId: string, signal?: AbortSignal) {
      return requestJson<{ dish_id: string; name: string; svg: string }>(`/api/graph/layered/${encodeURIComponent(requiredText(dishId, 'dishId'))}`, { base: 'pipeline', signal });
    },
    getGraphDishes(dishId = '', signal?: AbortSignal) {
      const query = dishId ? `?dish_id=${encodeURIComponent(dishId)}` : '';
      return requestJson<GraphExpansion>(`/api/graph/dishes${query}`, { base: 'pipeline', signal });
    },
    expandGraphNode(nodeId: string, signal?: AbortSignal) {
      return requestJson<GraphExpansion>(`/api/graph/expand/${encodeURIComponent(requiredText(nodeId, 'nodeId'))}`, { base: 'pipeline', signal });
    },
    async parseVideoToRecipe(_recipeId: string, _video: Blob, _signal?: AbortSignal): Promise<VideoRecipeParseResult> {
      throw new Error('视频解析接口尚未由后端实现；当前不能调用 POST /api/video/parse');
    },
    health(signal?: AbortSignal) {
      return requestJson<{ status?: string }>('/api/health/live', { base: 'pipeline', signal });
    },
    dependencyHealth(signal?: AbortSignal) {
      return requestJson<Record<string, unknown>>('/api/health/dependencies', { base: 'pipeline', signal });
    },
    recipeHealth(signal?: AbortSignal) {
      return requestJson<Record<string, unknown>>('/api/health', { base: 'recipe', signal });
    },
  };
  return client;
}

/** Same-origin client used by the browser app and simple local integrations. */
export const internalApi = createInternalApiClient();

export type InternalApiClient = ReturnType<typeof createInternalApiClient>;
