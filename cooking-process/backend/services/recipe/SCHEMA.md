# 精细化菜谱 Schema

本文档描述 `backend/services/recipe` 中菜谱精细化流程使用的数据结构、JSON 生成规则以及流式 API 事件格式。

## 1. 适用范围

菜谱处理由以下阶段组成：

1. `RecipeFormatter` 使用模型将输入菜谱整理为基础菜谱 JSON。
2. `TaskClassifier` 对每一个步骤进行分类，判断是否需要精细化。
3. `TaskRegistry` 根据分类结果选择一个预测任务。
4. 预测任务生成新的步骤文本，并写入最终菜谱的 `steps` 数组。

当前实现没有使用 Pydantic 或 JSON Schema 校验器。这里的“Schema”是提示词约定加上运行时代码约束；模型返回的 JSON 通过 `safe_json_parse` 解析。

## 2. 基础菜谱 JSON

### 2.1 结构

```json
{
  "name": "菜谱名称",
  "ingredients": ["食材1", "食材2"],
  "steps": ["步骤1", "步骤2"]
}
```

| 字段 | 类型 | 必需 | 说明 |
| --- | --- | --- | --- |
| `name` | `string` | 是（API 请求中必须非空） | 菜谱名称 |
| `ingredients` | `string[]` | 否 | 食材或调味品列表 |
| `steps` | `string[]` | 否 | 按执行顺序排列的烹饪步骤 |

### 2.2 标准化模型生成规则

`RecipeFormatter` 的提示词要求模型：

- 严格输出 JSON，不输出解释、Markdown 代码围栏或其他文本。
- 保留 `name`、`ingredients`、`steps` 三个字段；缺失信息使用空值。
- 保持食材和步骤的原始顺序。
- 保留原始计量单位和烹饪术语。
- 使用用户输入的语言。
- 只返回最终结果。

实际解析规则如下：

1. 先对模型响应执行 `strip()`。
2. `safe_json_parse` 使用正则 `\{.*\}`（跨行、贪婪匹配）提取第一个 `{` 到最后一个 `}` 之间的内容。
3. 如果提取不到对象，再尝试直接执行 `json.loads`。
4. 解析失败时返回传入的默认值，即原始输入菜谱。
5. 代码不会对字段名、字段类型、额外字段或数组元素进行严格校验；因此“符合 Schema”主要依赖模型遵守提示词。

## 3. 步骤分类 JSON

每个步骤都会单独发送给 `TaskClassifier`。模型应返回：

```json
{
  "step": "当前步骤原文",
  "task_category": ["temperature", "time"],
  "need_processing": true
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `step` | `string` | 当前步骤内容 |
| `task_category` | `string[]` | 一个或多个任务类别 |
| `need_processing` | `boolean` | 是否执行精细化预测 |

支持的 `task_category` 值：

| 值 | 含义 | 典型精细化目标 |
| --- | --- | --- |
| `shape` | 食材形状 | 块状、片状、丁状、丝状等 |
| `temperature` | 烹饪温度 | 将“大火”等模糊描述变为摄氏温度 |
| `time` | 烹饪时间 | 将“一会儿”等模糊描述变为具体时长 |
| `ingredient_amount` | 调味品用量 | 将“适量”等描述变为克数 |
| `other` | 其他步骤 | 不进行精细化 |

分类器支持多标签。例如同时包含火力和时长的步骤可以返回：

```json
{
  "step": "大火烹制一会儿",
  "task_category": ["temperature", "time"],
  "need_processing": true
}
```

分类失败或模型响应无法解析时，代码使用以下默认值：

```json
{
  "step": "原始步骤",
  "task_category": ["other"],
  "need_processing": false
}
```

## 4. 多标签选择规则

虽然分类 JSON 可以包含多个类别，但一次步骤处理只会实例化一个任务。`TaskRegistry` 按固定优先级从左到右选择第一个命中的类别：

```text
shape > temperature > time > ingredient_amount
```

例如：

- `[`"temperature"`, `"time"`]` 只执行温度任务。
- `[`"shape"`, `"temperature"`]` 只执行形状任务。
- 只有 `[`"other"`]` 或 `need_processing=false` 时，保留原步骤。

因此，当前实现不会在一次调用中同时补充同一步骤的温度和时间。

## 5. 精细化步骤输出

四个内置预测任务的模型输出类型都是 `string`，不是结构化 JSON：

```text
锅中加入食用油，油温达到180°C时放入蒜末爆香。
```

任务与约束如下：

| 任务 | 输出要求 |
| --- | --- |
| `shape` | 从 `AppConfig.shape_list` 中选择形状，并把形状写入步骤文本 |
| `temperature` | 输出单一具体温度，例如 `180°C`，不应输出范围 |
| `time` | 输出具体烹饪时间，通常以分钟表示 |
| `ingredient_amount` | 输出调味品的具体数量，提示词要求通常使用克（g） |

温度任务还会对响应中的温度范围进行后处理：例如 `160-180°C` 会被替换为中间值 `170°C`。除该规则外，预测任务不会进一步解析或校验文本。

## 6. 最终菜谱 JSON

`RecipeProcessor` 创建新的输出对象，只保留以下三个顶层字段：

```json
{
  "name": "菜谱名称",
  "ingredients": ["食材1", "食材2"],
  "steps": [
    "精细化后的步骤1",
    "原始或精细化后的步骤2"
  ]
}
```

生成规则：

1. 先使用标准化结果；标准化失败则使用输入菜谱。
2. 按 `steps` 原顺序逐项处理。
3. `need_processing=false` 时直接复制原步骤。
4. `need_processing=true` 且存在匹配任务时，用任务模型返回的字符串替换原步骤。
5. 没有匹配任务、任务调用异常或步骤处理异常时，保留原步骤。
6. 输出步骤数量和顺序与处理时使用的标准化菜谱一致。
7. 标准化模型可能返回的额外字段不会被复制到最终输出中。

## 7. HTTP API 请求 JSON

接口：`POST /api/process`

```json
{
  "recipe": {
    "name": "炒青菜",
    "ingredients": ["青菜", "蒜", "食用油", "盐"],
    "steps": ["青菜洗净切段", "锅中加油爆香蒜末"]
  },
  "model_type": "tongyi",
  "model_name": "qwen-max",
  "temperature": 0.7
}
```

请求规则：

- 请求体必须是 JSON。
- `recipe.name` 会执行 `strip()`，为空时返回 HTTP 400。
- `recipe.ingredients` 和 `recipe.steps` 缺省为 `[]`。
- `model_type` 可显式传入 `tongyi` 或 `deepseek`。
- `model_name` 可显式传入模型名称。
- `temperature` 缺省为 `0.7`。
- `model_type` 缺省时使用 `RECIPE_LLM_PROVIDER`，未配置则默认 `tongyi`；支持 `tongyi` 和 `deepseek`。
- 缺少当前提供方密钥时返回 HTTP 500，不进入菜谱处理流程：通义使用 `DASHSCOPE_API_KEY`，DeepSeek 使用 `DEEPSEEK_API_KEY`。
- `model_name` 缺省时使用 `RECIPE_LLM_MODEL`；再缺省则通义使用 `qwen-max`，DeepSeek 使用 `deepseek-chat`。

## 8. SSE 流式事件 JSON

该接口以 `text/event-stream` 返回事件。除 `start` 外，处理进度通过统一的 `progress` 事件发送，具体阶段由 `data.stage` 标识。

### `start`

```json
{
  "total_steps": 2,
  "recipe_name": "炒青菜"
}
```

### `progress` / `formatting`

```json
{
  "stage": "formatting",
  "formatted_recipe": {
    "name": "炒青菜",
    "ingredients": ["青菜"],
    "steps": ["青菜洗净切段"]
  }
}
```

### `progress` / `classifying`

```json
{
  "stage": "classifying",
  "step_index": 0,
  "total_steps": 2,
  "step_description": "青菜洗净切段"
}
```

### `progress` / `predicting`

```json
{
  "stage": "predicting",
  "step_index": 0,
  "total_steps": 2,
  "step_description": "青菜洗净切段",
  "task_category": ["shape"]
}
```

### `progress` / `step_complete`

```json
{
  "stage": "step_complete",
  "step_index": 0,
  "total_steps": 2,
  "completed_step": "青菜洗净后切成段状",
  "current_steps": ["青菜洗净后切成段状"]
}
```

### `complete`

事件数据就是第 6 节所述的最终菜谱 JSON。

### `error`

```json
{
  "message": "错误信息"
}
```

## 9. Schema 约束与实现边界

- 这是“提示词约定 + 宽松解析”，不是严格 JSON Schema 校验。
- `safe_json_parse` 的对象提取正则是贪婪匹配；模型响应中包含多个 JSON 对象时，可能提取出无法解析的拼接内容并触发回退。
- 模型输出的精细化步骤是自由文本，代码不保证一定包含温度、时间、形状或用量。
- 分类结果中的多标签不会合并执行，而是按优先级只执行一个任务。
- 发生解析、模型调用或任务执行异常时，系统倾向于保留原始菜谱或原始步骤，以保证流程可返回结果。

