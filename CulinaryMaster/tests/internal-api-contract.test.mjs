import assert from 'node:assert/strict';
import { createInternalApiClient, InternalApiError } from '../src/services/internalApiClient.ts';

const cases = [];
function test(name, run) { cases.push({ name, run }); }

const recipe = {
  name: '青椒炒肉丝',
  ingredients: ['150g青椒', '500g猪肉'],
  steps: ['青椒切丝。', '猪肉切丝并腌制。'],
};

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

test('流水线请求会使用明确的基础地址和标准化输入包装', async () => {
  let requestUrl;
  let requestInit;
  const api = createInternalApiClient({
    pipelineBaseUrl: 'http://pipeline.test:8003/',
    fetcher: async (url, init) => {
      requestUrl = url;
      requestInit = init;
      return jsonResponse({ status: 'ok', output_filename: 'result.json' });
    },
  });

  const result = await api.runAutoRecipe(recipe);
  assert.equal(requestUrl, 'http://pipeline.test:8003/api/auto-recipe/run');
  assert.deepEqual(JSON.parse(requestInit.body), {
    source: 'content',
    input_type: 'structured_json',
    content: recipe,
  });
  assert.equal(result.status, 'ok');
});

test('HTTP 错误保留状态码和响应详情', async () => {
  const api = createInternalApiClient({
    pipelineBaseUrl: 'http://pipeline.test',
    fetcher: async () => jsonResponse({ detail: 'Neo4j unavailable' }, 503),
  });

  await assert.rejects(api.health(), error => {
    assert.ok(error instanceof InternalApiError);
    assert.equal(error.status, 503);
    assert.equal(error.path, '/api/health/live');
    assert.deepEqual(error.details, { detail: 'Neo4j unavailable' });
    return true;
  });
});

test('设备预览请求携带设备类型并使用统一端点', async () => {
  let requestUrl;
  let requestBody;
  const api = createInternalApiClient({
    pipelineBaseUrl: 'http://pipeline.test:8003',
    fetcher: async (url, init) => {
      requestUrl = url;
      requestBody = JSON.parse(init.body);
      return jsonResponse({ filename: 'dish.json', device_type: 'steam_roast', workflow_steps: [], warnings: [], text: '{}' });
    },
  });
  const result = await api.getDevicePreview('dish.json', 'steam_roast');
  assert.equal(requestUrl, 'http://pipeline.test:8003/api/auto-recipe/device-preview');
  assert.deepEqual(requestBody, { filename: 'dish.json', device_type: 'steam_roast' });
  assert.equal(result.device_type, 'steam_roast');
});

test('精细化请求消费 SSE complete 并触发 start/progress 回调', async () => {
  const callbacks = [];
  const sse = [
    'event: start\ndata: {"total_steps":2,"recipe_name":"青椒炒肉丝"}\n\n',
    'event: progress\ndata: {"stage":"step_complete","stepIndex":1,"totalSteps":2}\n\n',
    'event: complete\ndata: {"name":"精细化青椒炒肉丝","ingredients":["青椒 150g"],"steps":["备菜","翻炒"]}\n\n',
  ].join('');
  const api = createInternalApiClient({
    recipeBaseUrl: 'http://recipe.test:5001',
    recipeProcessPath: '/api/process',
    onStart: event => callbacks.push(['start', event]),
    onProgress: event => callbacks.push(['progress', event]),
    fetcher: async (url, init) => {
      assert.equal(url, 'http://recipe.test:5001/api/process');
      assert.equal(new Headers(init.headers).get('accept'), 'text/event-stream');
      return new Response(sse, { headers: { 'Content-Type': 'text/event-stream' } });
    },
  });

  const result = await api.refineRecipe(recipe);
  assert.deepEqual(result, { name: '精细化青椒炒肉丝', ingredients: ['青椒 150g'], steps: ['备菜', '翻炒'] });
  assert.deepEqual(callbacks.map(item => item[0]), ['start', 'progress']);
});

test('菜谱细化请求不固定供应商，由本机服务配置选择模型', async () => {
  let requestBody;
  const api = createInternalApiClient({
    fetcher: async (_url, init) => {
      requestBody = JSON.parse(init.body);
      return new Response('event: complete\ndata: {"name":"菜谱","ingredients":[],"steps":[]}\n\n', {
        headers: { 'Content-Type': 'text/event-stream' },
      });
    },
  });

  await api.refineRecipe(recipe);

  assert.equal(requestBody.model_type, undefined);
  assert.equal(requestBody.model_name, undefined);
  assert.equal(requestBody.temperature, 0.7);
});

test('无效菜谱在发起网络请求前被拒绝', async () => {
  let called = false;
  const api = createInternalApiClient({ fetcher: async () => { called = true; return jsonResponse({}); } });
  assert.throws(() => api.runAutoRecipe({ name: '', ingredients: [], steps: [] }), TypeError);
  assert.equal(called, false);
});

test('图谱路径参数会进行 URL 编码', async () => {
  let requestUrl;
  const api = createInternalApiClient({
    pipelineBaseUrl: 'http://pipeline.test',
    fetcher: async url => { requestUrl = url; return jsonResponse({ nodes: [], edges: [] }); },
  });
  await api.expandGraphNode('stage/青椒 1');
  assert.equal(requestUrl, 'http://pipeline.test/api/graph/expand/stage%2F%E9%9D%92%E6%A4%92%201');
});

for (const { name, run } of cases) {
  await run();
  console.log(`PASS ${name}`);
}
console.log(`${cases.length} internal API contract checks passed`);
