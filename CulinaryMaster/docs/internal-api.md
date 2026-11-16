# CulinaryMaster 内部接口对接说明

## 服务地址与边界

| 服务 | 框架 | 默认地址 | 用途 |
| --- | --- | --- | --- |
| 菜谱精细化 | FastAPI + Uvicorn | `http://127.0.0.1:5001` | `POST /api/process`，SSE 返回细化进度和菜谱；FastAPI 文档位于 `/docs`，OpenAPI 位于 `/openapi.json` |
| 工艺/图谱 | FastAPI + Uvicorn | `http://127.0.0.1:8003` | Auto_Recipe 工艺流水线、候选动作预览、图谱读写；FastAPI 文档位于 `/docs`，OpenAPI 位于 `/openapi.json` |

两个后端均以 FastAPI 应用提供 HTTP 接口，并由 Uvicorn 运行；可分别访问 `http://127.0.0.1:5001/docs` 和 `http://127.0.0.1:8003/docs` 查看交互文档，访问 `/openapi.json` 获取 OpenAPI 描述。在当前 Vite 开发环境中，`/api/r2c/*` 会代理到 5001 并剥掉 `/api/r2c` 前缀；其他 `/api/*` 代理至 8003。这个代理和本机服务启动器只用于开发，不是生产 API Gateway，也不应直接暴露到公网。生产/跨主机对接需要调用方配置可达的服务 URL、网络访问策略和身份验证；Python 服务源码位于独立项目中，不由当前前端仓库管理。

客户端配置：

```ts
import { createInternalApiClient } from './src/services/internalApiClient';

const api = createInternalApiClient({
  pipelineBaseUrl: process.env.COOKING_PIPELINE_URL, // 8003 服务基址
  recipeBaseUrl: process.env.RECIPE_SERVICE_URL, // 5001 服务基址
  recipeProcessPath: '/api/process', // 直连 5001；若经过当前 Vite 代理，使用默认 /api/r2c/process
  authToken: process.env.INTERNAL_API_TOKEN, // 若你的部署网关启用 Bearer 鉴权
});
```

## 对外主链路：一个输入接口与一个最终输出接口

对接方只需要先理解下面两个业务接口。第一个接口接收原始/简单菜谱并完成烹饪文本精细化；第二个接口接收精细化后的菜谱并启动外部工艺流水线。两者之间的结果由调用方保存并传递。

### 1. 首个输入接口：菜谱精细化

```text
POST http://127.0.0.1:5001/api/process
Content-Type: application/json
Accept: text/event-stream
```

请求体是尚未精细化的简单菜谱，必须包含菜名、食材数组和步骤数组。食材和步骤应为可读文本；视频文件不在这个接口上传。

```json
{
  "recipe": {
    "name": "青椒炒肉丝",
    "ingredients": [
      "150g青椒",
      "500g猪肉",
      "3g盐",
      "10ml料酒"
    ],
    "steps": [
      "青椒切丝。",
      "猪肉切丝，加入盐、淀粉和料酒拌匀。",
      "加热后放入肉丝翻炒，再加入青椒。"
    ]
  },
  "model_type": "tongyi",
  "model_name": "qwen-max",
  "temperature": 0.7
}
```

该接口使用 SSE 返回 `start`、`progress`、`complete` 或 `error` 事件。调用方真正需要保存并传给下一阶段的是 `complete` 事件中的统一菜谱对象：

```json
{
  "name": "青椒炒肉丝",
  "ingredients": [
    "150g青椒",
    "500g猪肉",
    "3g盐",
    "10ml料酒"
  ],
  "steps": [
    "将青椒切成均匀细丝，猪肉切丝并用盐、淀粉、料酒腌制。",
    "锅具预热至目标温度，加入食用油，先爆香姜蒜。",
    "加入肉丝快速翻炒至变色，再加入青椒丝翻炒至熟。"
  ]
}
```

### 2. 最终输出接口：外部工艺流水线

```text
POST http://127.0.0.1:8003/api/auto-recipe/run
Content-Type: application/json
```

请求体中的 `content` 就是上一个接口 `complete` 事件得到的精细化菜谱，不要把 5001 的 SSE 包装、`progress` 事件或原始视频内容传入这里：

```json
{
  "source": "content",
  "input_type": "structured_json",
  "content": {
    "name": "青椒炒肉丝",
    "ingredients": [
      "150g青椒",
      "500g猪肉",
      "3g盐",
      "10ml料酒"
    ],
    "steps": [
      "将青椒切成均匀细丝，猪肉切丝并用盐、淀粉、料酒腌制。",
      "锅具预热至目标温度，加入食用油，先爆香姜蒜。",
      "加入肉丝快速翻炒至变色，再加入青椒丝翻炒至熟。"
    ]
  }
}
```

成功时，`status` 为 `ok`，最终业务产物的核心内容在 `final_json` 中：

```json
{
  "status": "ok",
  "dish_id": "dish_example",
  "output_filename": "青椒炒肉丝_example.json",
  "final_json": {
    "dish": {
      "dish_id": "dish_example",
      "name": "青椒炒肉丝"
    },
    "ingredients": [],
    "tags": [],
    "phases": [],
    "abstracts": {},
    "steps": {}
  }
}
```

字段含义：`ingredients` 是结构化食材，`tags` 是温度/时间/设备等标签，`phases` 是有序烹饪阶段，`abstracts` 是阶段下的抽象动作，`steps` 是抽象动作下的具体步骤、动作和参数。数组和对象的实际内容由流水线根据输入生成。

`final_json` 是工艺文件和知识图谱的共同数据源：`output_filename` 用于生成机械臂候选工艺文件，`dish_id` 用于查询导入后的图谱。需要注意，当前 8003 服务没有一个单独的 HTTP 响应同时返回“工艺文件文本”和“已导入图谱”；成功调用 `/api/auto-recipe/run` 后，系统还会用同一个 `output_filename` 调用以下两个内部接口完成最终落地：

```text
POST /api/auto-recipe/robot-preview       -> 候选工艺/机械臂动作 calls、warnings、text
POST /api/auto-recipe/import-graph        -> Neo4j 图谱导入结果和统计数量
```

因此，对外描述时可以把最终输出概括为：`final_json`（结构化工艺数据）+ `robot-preview.text`（候选工艺文件内容）+ `import-graph` 返回的 `dish_id`/导入统计。`robot-preview` 仍是候选文件，不代表已经向真实设备下发指令。

状态处理要求：`ok` 才能进入工艺文件和图谱落地；`pending_review` 表示需要人工审核，不能当作最终可执行输出；`failed` 需要根据 `stage`、`failure` 和 `message` 处理。

## 核心数据约定

细化输入和流水线输入都采用简单、稳定的业务结构：

```json
{
  "name": "青椒炒肉丝",
  "ingredients": ["150g青椒", "500g猪肉"],
  "steps": ["青椒切丝。", "猪肉切丝并腌制。"]
}
```

项目中的源数据 `0_青椒炒肉丝_cooking.json` 使用 `{ "name", "recipeIngredient", "recipeInstructions" }`。适配时映射 `recipeIngredient` → `ingredients`、`recipeInstructions` → `steps`；这个源文件是输入/细化展示样例，不是 8003 `final_json` 的工艺图谱输出格式。

## 内部及后续落地端点

下面是主链路之外的健康检查、工艺文件生成和图谱查询接口。对接方不需要把它们当作首个输入或最终主输出；它们用于主输出落地、查询和展示。

| 方法与路径 | 客户端方法 | 输入 | 成功输出/行为 |
| --- | --- | --- | --- |
| `GET /api/health` (5001) | `recipeHealth()` | 无 | 细化服务健康信息；实际字段由外部服务决定 |
| `POST /api/process` (5001, SSE) | `refineRecipe(recipe)` | `{ recipe: { name, ingredients, steps }, model_type, model_name, temperature }` | `start`、`progress`、`complete` 事件；客户端最终 resolve `{ name, ingredients, steps }` |
| `GET /api/health/live` (8003) | `health()` | 无 | 轻量存活状态，预期 `{ "status": "ok" }` |
| `GET /api/health/dependencies` (8003) | `dependencyHealth()` | 无 | Neo4j 等依赖状态；可能为 degraded，不等于 HTTP 服务未启动 |
| `POST /api/auto-recipe/run` (8003) | `runAutoRecipe(recipe)` | 客户端收 `{name, ingredients, steps}`，线上 body 包装为下方结构 | `status`: `ok` / `pending_review` / `failed`；成功通常含 `output_filename`, `final_json` |
| `GET /api/auto-recipe/outputs/{filename}` (8003) | `getAutoRecipeOutput(filename)` | 输出文件名 | 读取结构化工艺 JSON |
| `POST /api/auto-recipe/robot-preview` (8003) | `getRobotPreview(filename)` | `{ "filename": "..." }` | `{ filename, dish, calls, warnings, text }` 候选动作；不是设备下发 |
| `POST /api/auto-recipe/import-graph` (8003) | `importAutoRecipeGraph(filename)` | `{ "filename": "..." }` | 菜品 ID、阶段/抽象/步骤数量和跳过组 |
| `GET /api/graph/layered/{dish_id}` (8003) | `getLayeredGraphSvg(dishId)` | 路径菜品 ID | `{ dish_id, name, svg }` |
| `GET /api/graph/dishes?dish_id={id}` (8003) | `getGraphDishes(dishId?)` | 可选菜品 ID | `{ nodes, edges }` |
| `GET /api/graph/expand/{node_id}` (8003) | `expandGraphNode(nodeId)` | 路径节点 ID | `{ nodes, edges }` |

流水线线上输入包装：

```json
{
  "source": "content",
  "input_type": "structured_json",
  "content": {
    "name": "青椒炒肉丝",
    "ingredients": ["150g青椒", "150g红椒", "500g猪肉"],
    "steps": ["生姜切丝，蒜切片。", "青椒切丝，红椒切丝。"]
  }
}
```

成功输出示意（真实 `final_json` 含完整 ingredients/tags/phases/abstracts/steps，具体 ID 和字段由流水线产生）：

```json
{
  "status": "ok",
  "dish_id": "dish_example",
  "output_filename": "青椒炒肉丝_example.json",
  "final_json": {
    "dish": { "dish_id": "dish_example", "name": "青椒炒肉丝" },
    "ingredients": [],
    "tags": [],
    "phases": [],
    "abstracts": {},
    "steps": {}
  }
}
```

三种业务状态要分开处理：`ok` 可继续读取输出/生成候选动作/导入图谱；`pending_review` 是需要人工审核的结果，不是成功可执行工艺；`failed` 需检查 `stage`、`failure`、`message`。候选机器人文本可能包含 `warnings`，必须保留并由适配方审核；本系统没有真实设备下发端点。

## 精细化菜谱测试实例

当前仓库保留了对应的联调样例：`docs/examples/青椒炒肉丝-refine-request.json`、`docs/examples/青椒炒肉丝-refined-response.json` 和 `docs/examples/青椒炒肉丝-pipeline-request.json`。原始数据映射后的简单菜谱结构如下：

```json
{
  "id": 0,
  "name": "青椒炒肉丝",
  "recipeIngredient": [
    "150g青椒", "150g红椒", "500g猪肉", "3g盐", "10ml料酒",
    "10g淀粉", "10g生姜", "10g蒜", "10ml酱油"
  ],
  "recipeInstructions": [
    "生姜切丝，蒜切片。", "青椒切丝，红椒切丝。",
    "猪肉切丝，加入盐、淀粉、料酒，拌匀。",
    "加热至160℃，倒入10ml食用油，放入姜蒜爆香。",
    "倒入肉丝，加入酱油，翻炒60s。",
    "放入青椒丝、红椒丝，翻炒30s，出锅。"
  ]
}
```

映射到 5001 精细化调用的 `recipe` 字段：

```json
{
  "recipe": {
    "name": "青椒炒肉丝",
    "ingredients": ["150g青椒", "150g红椒", "500g猪肉", "3g盐", "10ml料酒", "10g淀粉", "10g生姜", "10g蒜", "10ml酱油"],
    "steps": ["生姜切丝，蒜切片。", "青椒切丝，红椒切丝。", "猪肉切丝，加入盐、淀粉、料酒，拌匀。", "加热至160℃，倒入10ml食用油，放入姜蒜爆香。", "倒入肉丝，加入酱油，翻炒60s。", "放入青椒丝、红椒丝，翻炒30s，出锅。"]
  },
  "model_type": "tongyi",
  "model_name": "qwen-max",
  "temperature": 0.7
}
```

`complete` 是 SSE 事件，不是单个 HTTP JSON 响应。事件数据会包含细化后的 `name`、`ingredients`、`steps`。可运行客户端契约测试（不访问真实后端）：

完整的精细化输出示例也单独放在 [`docs/examples/青椒炒肉丝-refined-response.json`](examples/青椒炒肉丝-refined-response.json)。其内容使用上面的数据集字段和值转换为接口的统一输出结构；这是供联调解析器和下游映射使用的样例，并非本次在线调用模型的结果。

```powershell
npm run test:internal-api
npm run check:internal-services
```

第一条是离线契约测试，不访问真实后端；第二条会探测默认的 5001、8003 服务及 8003 的依赖状态，若服务地址不同可通过 `RECIPE_SERVICE_URL`、`COOKING_PIPELINE_URL` 环境变量覆盖。实际连通测试需先分别启动并配置这些服务；调用 LLM 精细化需要配置服务端 API Key，图导入还要求 Neo4j 可用。

## 错误与未完成范围

- 客户端对 JSON 错误响应抛出 `InternalApiError`，含 `status`、`path`、`details`；取消请求保留标准 `AbortError`。
- `POST /api/video/parse` 目前仅是兼容预留契约，外部 Python 服务没有该路由，不能视为可用接口。
- 审核详情/保存/批准/恢复等服务端路由目前没有加入本对接客户端的正式支持范围；需要先明确审核调用流程并在服务端实测。
- `GET /api/config`、`GET /api/neo4j/status` 可能泄漏 key/密码字段，避免对接和暴露；服务端完成脱敏与访问控制后再评估。
- 两个后端服务源码分别位于工作区同级的 `cooking-process/backend/services/recipe` 和 `20260707-cooking-v3/cooking`；接口契约与前端接线保持一致。部署前仍需在目标环境做真实联调、确认 CORS/鉴权、健康响应及字段版本。
- 任务状态、菜谱/设备/工艺本地库和“派发设备”当前不属于可共享的 HTTP API；执行中心仍是浏览器本地模拟。
