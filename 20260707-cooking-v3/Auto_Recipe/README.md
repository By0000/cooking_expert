# Auto_Recipe：菜谱自动结构化流水线

将任意形式的菜谱（纯文本 / Markdown / 结构化JSON）自动转化为可导入知识图谱的
标准JSON，产出格式对齐 `cooking-v3` 项目 `graph_engine.py` 的
`create_dish / write_tags / write_phases / write_abstracts / write_steps`
五个写入方法的入参形态。

当前版本是**全自动批处理**：全流程无人工介入即可跑完；只有校验发现问题
（状态链断裂、阶段覆盖不全等）或LLM调用失败时才会中断，转入对应队列等待
人工处理。人工审核/失败处理这两块目前是"落盘文件 + 人工编辑"的占位实现，
预留了后续升级为Agent自动处理的接口（见文末"可升级点"）。

## 目录

- [整体流程](#整体流程)
- [目录结构](#目录结构)
- [各阶段详解](#各阶段详解)
- [数据契约](#数据契约)
- [配置](#配置)
- [使用方法](#使用方法)
- [可升级点](#可升级点)

## 整体流程

```
原始菜谱(任意形式)
   │
   ▼
[阶段1] 输入适配层 (adapters/)          —— 纯代码，不调用LLM
   │  归一化成统一的 RecipeDraft { raw_text, hint_name, hint_ingredients, hint_steps }
   ▼
[阶段2] 标准化 + 食材结构化 (standardize/)  —— LLM调用
   │  { dish_id, name, ingredients:[{name,amount,unit,category}], steps:[str] }
   ▼
[阶段3] 步骤精细化 (refine/)              —— 逐步骤LLM调用（分类+改写）
   │  同结构，steps内容更精确（"大火"→"180°C"，"适量"→"5g"）
   ▼
[阶段4] 结构分解 (structure/)             —— 多次LLM调用，拆成四层
   │  4a 标签(tags) → 4b 阶段划分(phases) → 4c 抽象步骤聚类(abstracts) → 4d 状态链+depends_on(steps)
   ▼
[阶段5] 校验 (validation/)                —— 纯代码规则，不调用LLM
   │  schema校验 / 状态链完整性 / depends_on引用 / 阶段覆盖率
   ▼
   ├─ 有error级问题 ──▶ [阶段6] 人工审核队列 (review/)：落盘等待人工修复，
   │                     修复后用 --resume-review 续跑
   │
   └─ 无error（可能有warning） ──▶ [阶段7] 输出组装 (storage/)
                                     落盘 data/output/{dish_id}_graph.json

任意阶段抛异常（含LLM重试耗尽）──▶ 失败队列 (review/failed_queue.py)：
                                    落盘完整上下文，流水线该菜谱终止
```

流水线由 `pipeline/runner.py` 的 `run_pipeline()` 统一编排，每个阶段独立
try/except，失败即中断并落盘上下文，不会用降级的空结构污染下游。

## 目录结构

```
Auto_Recipe/
├── run.py                     命令行入口
├── requirements.txt
├── config/
│   ├── config.json             LLM渠道配置（协议/模型/API Key/任务映射）
│   ├── constants.py             固定枚举：SHAPE_LIST / TAG_DIMENSIONS / PHASE_DEFINITIONS / TASK_PRIORITY
│   └── settings.py               配置加载器 + 数据目录路径
├── adapters/                   【阶段1】输入适配
│   ├── base.py                   RecipeDraft 统一输出结构
│   ├── text_adapter.py            纯文本/Markdown → RecipeDraft
│   ├── structured_json_adapter.py 结构化JSON（v3的recipeIngredient/recipeInstructions等）→ RecipeDraft
│   └── dispatcher.py              按文件后缀/显式input_type路由到具体adapter
├── standardize/                【阶段2】标准化+食材结构化
│   ├── prompts.py                 LLM prompt模板
│   └── standardizer.py            standardize() 主逻辑，生成dish_id
├── refine/                     【阶段3】步骤精细化
│   ├── classifier.py               逐步骤分类（shape/temperature/time/ingredient_amount/other）
│   ├── base_task.py                 精细化任务抽象基类
│   ├── shape_task.py / temperature_task.py / time_task.py / ingredient_task.py  四种具体任务
│   ├── task_registry.py             按优先级选任务
│   └── refiner.py                   refine_recipe() 编排入口
├── structure/                   【阶段4】结构分解
│   ├── tags.py                      4a L1标签抽取
│   ├── phases.py                    4b L2阶段划分（固定三阶段：备菜/烹调/美化）
│   ├── abstracts.py                 4c L3抽象步骤聚类 + 一致性检查
│   ├── state_pool.py                 状态池：追踪"食材/中间产物名 → 产出它的step_id"
│   ├── steps.py                      4d L4状态链+depends_on构建
│   └── structurer.py                 structure_recipe() 编排入口
├── validation/                   【阶段5】校验
│   ├── schema.py                    JSON Schema定义（对齐v3的write_*入参schema）
│   ├── issue.py                      统一Issue数据结构
│   └── validator.py                  validate_recipe_graph() 规则校验主逻辑
├── review/                       【阶段6】人工审核 + 失败队列
│   ├── queue.py                      审核队列：落盘/读取resolved结果
│   └── failed_queue.py                失败队列：落盘异常上下文
├── storage/                      落盘与组装
│   ├── intermediate.py               每阶段中间产物落盘/读取
│   ├── assembler.py                   assemble_final_json() 组装最终图谱JSON
│   └── output_writer.py               落盘到 data/output/
├── llm/                          LLM调用层
│   ├── client.py                      Anthropic/OpenAI双协议httpx直连
│   └── json_utils.py                   JSON提取解析 + 带重试的call_llm_json
├── pipeline/                     流水线编排
│   ├── stages.py                      每个阶段包装成统一调用形式
│   └── runner.py                      run_pipeline() / resume_from_review() 主入口
└── data/
    ├── input/                        待处理菜谱文件放这里
    ├── intermediate/{dish_id}/       每阶段中间产物：01_draft → 02_standardized → 03_refined → 04_structured
    ├── output/                        最终图谱JSON：{dish_id}_graph.json
    ├── review/                        待人工审核的菜谱：{dish_id}_review.json
    └── failed/                        失败队列：{dish_id}_failed.json
```

## 各阶段详解

### 阶段1：输入适配层（adapters/）

纯代码，不调用LLM。职责是把"任何形式"的输入归一化成统一的 `RecipeDraft`：

```python
@dataclass
class RecipeDraft:
    source_type: str            # "text" | "markdown" | "structured_json"
    raw_text: str                 # 原始文本，交给阶段2的LLM理解
    hint_name: str = ""            # 从文件名/已有字段猜测的菜名
    hint_ingredients: list = []    # 若输入已有明确食材列表，直接传递
    hint_steps: list = []          # 若输入已有明确步骤列表，直接传递
    source_ref: str = ""           # 原始文件路径，便于追溯
```

当前支持两种输入：
- **纯文本/Markdown**（`text_adapter.py`）：不做规则解析，正文原样传给阶段2，
  只提取文件名作为 `hint_name`。
- **结构化JSON**（`structured_json_adapter.py`）：兼容 `recipeIngredient`/
  `recipeInstructions`（v3项目 schema.org 风格）和 `ingredients`/`steps`
  两种常见字段名，纯规则映射，不需要LLM。

`dispatcher.py` 是统一入口，按文件后缀或显式 `input_type` 参数路由。

### 阶段2：标准化 + 食材结构化（standardize/）

调用LLM一次，把 `RecipeDraft` 转成规整的 recipe dict：

```python
{
  "dish_id": "dish_青椒炒肉丝",           # 由菜名清洗生成，作为后续所有层级的主键
  "name": "青椒炒肉丝",
  "ingredients": [
    {"name": "青椒", "amount": 150, "unit": "g", "category": "ingredient"},
    {"name": "盐", "amount": None, "unit": "适量", "category": "seasoning"}
  ],
  "steps": ["青椒切丝。", "猪肉切丝，加盐腌制。", ...]
}z
```

`category` 只能是 `ingredient`/`seasoning`/`intermediate`（`config/constants.py`
里的 `STATE_CATEGORIES`），无法确定用量时 `amount` 填 `null`，不强行编造数字。

### 阶段3：步骤精细化（refine/）

逐步骤处理，把模糊表达替换成具体数值。分两步：

1. **分类**（`classifier.py`）：调用LLM判断每个步骤属于哪些类别——
   `shape`（形状不明确）/ `temperature`（温度模糊）/ `time`（时长模糊）/
   `ingredient_amount`（调味品用量模糊）/ `other`（无需处理）。
2. **按优先级精细化**（`task_registry.py` + 四个 `*_task.py`）：命中多个类别时，
   按 `config/constants.py` 里 `TASK_PRIORITY = ["shape","temperature","time","ingredient_amount"]`
   的顺序只选一种任务处理，调用对应任务的 `predict()` 改写步骤文本。

   - `shape_task.py`：形状必须从固定的 `SHAPE_LIST`（块状/片状/丝状...）中选，
     不允许LLM自造新形状——这是用户明确要求固定的枚举。
   - `temperature_task.py`：额外做了范围值压中点的后处理（"160-180°C"→"170°C"）。

单个步骤精细化失败时保留原文，不阻断整条流水线。

### 阶段4：结构分解（structure/）

这是最核心也最复杂的阶段，把精细化后的扁平 `steps` 列表拆解成图谱需要的
四层结构，拆成四个子步骤依次调用LLM：

**4a 标签抽取**（`tags.py`）：给LLM完整菜谱，输出 `[{dimension, value}]`，
维度固定为 `config/constants.py` 的 `TAG_DIMENSIONS`（菜系/口味/技法/场景/难度），
防止LLM发散出新维度导致跨菜谱标签无法比较。

**4b 阶段划分**（`phases.py`）：把步骤列表整体交给LLM，只让它给每个步骤索引
标注所属阶段序号（`{"0": 1, "1": 1, "2": 2, ...}`），不重新生成步骤文本，
避免LLM在这一步意外改写内容。三阶段定义（备菜/烹调/美化）是固定常量，
不需要LLM生成。

**4c 抽象步骤聚类**（`abstracts.py`）：对每个阶段内部的步骤子列表，让LLM把
连续/语义相关的具体步骤聚合成"抽象步骤"分组（如"猪肉预处理"）。聚类完成后
用 `check_cluster_coverage()` 做一致性检查：每个步骤索引必须且只能出现在
一个分组里，不一致的情况记录成issue交给阶段5。

**4d 状态链+依赖构建**（`steps.py` + `state_pool.py`）：按抽象步骤分组分别
调用LLM（控制单次输入规模），每组内：
- LLM负责抽取 `actions`/`times`，并给出每个步骤的 `input_state`/`output_state`
  名称与分类。Prompt里会把当前**状态池**中已知的食材/中间产物名称告诉LLM，
  引导它复用已有名称而不是编造新名字。
- `depends_on` 优先用**规则**从状态池推断：如果步骤A的 `input_state.name`
  命中状态池中某条目，且该条目是由步骤B产出的，则A依赖B——这一步不依赖LLM，
  是纯代码逻辑（`StatePool.find_producer()`）。
- 规则推断不出、但LLM认为步骤间确实存在顺序关系时（如设备占用、时间穿插），
  LLM会给出 `uncertain_depends_on_hint` 文字提示，不会强行编造 `depends_on`，
  这类情况转成warning级issue留给人工复核。

状态池（`StatePool`）是贯穿整个阶段4d的关键数据结构：初始状态=原始食材列表，
每处理完一组步骤就把新产出的中间产物注册进池子，供后续组复用。

### 阶段5：校验（validation/）

纯代码规则，不调用LLM，产出 `Issue` 列表：

- **schema校验**（`schema.py`）：字段类型是否符合 v3 项目 `write_*` 工具的
  input_schema。
- **状态链完整性**：`input_state.name`/`output_state.name` 是否为空。
- **depends_on引用检查**：引用的 `step_id` 是否在同一抽象步骤分组内存在。
- **阶段覆盖率**：三阶段是否都至少有一个抽象步骤，避免LLM划分失衡导致某阶段
  为空。
- **不确定依赖提示**：把阶段4d遗留的 `uncertain_depends_on_hint` 转成warning。

每条issue有 `severity`：`error`（阻断自动放行，转入阶段6）或 `warning`
（不阻断，随最终结果一起返回供参考）。

### 阶段6：人工审核队列 + 失败队列（review/）

- **审核队列**（`queue.py`）：当阶段5产出error级issue时，把完整的
  `recipe`+`structured`+`issues` 落盘到 `data/review/{dish_id}_review.json`，
  流水线在此暂停。人工直接编辑该文件里的 `structured` 字段修复问题，把
  `status` 改成 `"resolved"`，再用 `python run.py --resume-review {dish_id}`
  续跑完阶段7。
- **失败队列**（`failed_queue.py`）：任意阶段抛异常（含LLM重试耗尽）时，把
  该菜谱的完整上下文（阶段名、异常信息、traceback、当时的数据）落盘到
  `data/failed/{dish_id}_failed.json`，流水线终止，不产出降级数据。

当前这两个队列都是"纯落盘，等人工"的占位实现，具体见文末"可升级点"。

### 阶段7：输出组装（storage/）

只有阶段5全部通过（或只剩warning）才会走到这里。`assembler.py` 把
recipe（食材）+ structured（tags/phases/abstracts/steps）拼装成最终JSON，
剔除所有内部调试字段（下划线前缀），`output_writer.py` 落盘到
`data/output/{dish_id}_graph.json`。

这份JSON的结构直接对齐 v3 项目五个写入方法的入参。独立命令行可以通过
`storage/graph_importer.py` 手动导入；整合后的 v3 Web 工作台也提供
`/api/auto-recipe/import-graph` 接口和“导入 Neo4j”按钮。流水线成功后仍不会
未经确认自动写库，避免一次 LLM 结果直接覆盖现有图谱。

## 数据契约

各阶段之间传递的核心字段，一张图看懂：

```
RecipeDraft (阶段1输出)
  ├─ raw_text, hint_name, hint_ingredients, hint_steps
  ▼
recipe (阶段2输出，阶段3原地修改steps)
  ├─ dish_id, name
  ├─ ingredients: [{name, amount, unit, category}]
  └─ steps: [str]
  ▼
structured (阶段4输出)
  ├─ tags: [{dimension, value}]
  ├─ phases: [{name, ord, description}]
  ├─ abstracts: {ord: [{name}]}
  └─ steps: {abstract_id: [{step_id, name, actions, times, depends_on,
                             input_state:{name,category,source,produced_in},
                             output_state:{同上}}]}
  ▼
final_json (阶段7输出，= data/output/{dish_id}_graph.json)
  ├─ dish: {dish_id, name}
  ├─ ingredients
  ├─ tags / phases / abstracts / steps  (剔除内部调试字段后的structured)
```

## 配置

`config/config.json`：LLM渠道配置，格式对齐 v3 项目 `llm_client.py`：

```json
{
  "llm": {
    "channels": { "glm": {"base_url":..., "api_key":..., "model":..., "protocol":"anthropic"} },
    "task_mapping": { "standardize": "glm", "classify": "glm", "refine": "glm", "structure": "glm" }
  },
  "pipeline": { "max_llm_retry": 2, "keep_intermediate": true, "auto_review_on_issue": true }
}
```

使用前需要把 `api_key` 换成真实值。`config/constants.py` 里是各阶段用到的
固定枚举（形状列表、标签维度、阶段定义、任务优先级），改枚举不需要改流水线
代码。

## 使用方法

```bash
# 处理单个文件（结构化JSON）
python run.py --file data/input/some_recipe.json

# 处理单个文件（纯文本，显式指定类型）
python run.py --file data/input/some_recipe.txt --type text

# 批量处理目录下所有文件
python run.py --batch data/input

# 人工审核完成后（review文件status改成resolved），继续跑完剩余阶段
python run.py --resume-review dish_青椒炒肉丝
```

`run_pipeline()` 返回三种状态：
- `status: "ok"` —— 成功，`output_path` 指向最终图谱JSON
- `status: "pending_review"` —— 有error级issue，等待人工审核，`review_path` 指向待处理文件
- `status: "failed"` —— 某阶段异常终止，`failed_path` 指向失败上下文文件

## 可升级点

代码里用「【可升级点】」注释标注了预留的扩展位置，核心是几处：

1. **人工审核 → Agent自动审核**：`review/queue.py` 的落盘格式
   （recipe+structured+issues+resolution）就是Agent读取上下文、修复后写回的
   接口。把"人工编辑JSON"换成"Agent调用工具修复"，`pipeline/runner.py`的
   `resume_from_review()` 调用方式不需要变。
2. **失败队列 → Agent自动重试**：`review/failed_queue.py` 落盘了出错阶段名、
   异常信息、当时的完整上下文，未来Agent可以据此重新驱动 pipeline 中对应
   阶段，不需要改落盘格式。
3. **新增输入形式**（PDF/OCR/网页）：只需在 `adapters/` 下新增一个
   `xxx_adapter.py`，在 `dispatcher.py` 里注册路由分支，阶段2及之后代码
   完全不用改。
4. **新增精细化任务类型**：新增 `refine/xxx_task.py` 继承 `RefineTask`，
   在 `task_registry.py` 注册，在 `config/constants.py` 的 `TASK_PRIORITY`
   插入优先级位置，同步更新 `classifier.py` 的判断标准表。
5. **图数据库导入**：`storage/graph_importer.py` 已按
   `create_dish → write_tags → write_phases → write_abstracts → write_steps`
   顺序实现，并接入 v3 Web 工作台。后续可在人工确认机制成熟后，再决定是否
   把当前的显式按钮升级成流水线成功后的自动导入。

## 已知限制（当前版本范围之外）

- 不支持PDF/图片OCR/网页URL输入。
- 不会在流水线结束时自动写入Neo4j；可以通过命令行或 v3 Web 工作台显式导入。
- `dish_id` 生成规则比较简单（菜名清洗+下划线拼接），中文菜名没有稳定转
  拼音方案，同名菜谱会产生相同 `dish_id`（覆盖写入）。
- `depends_on` 目前只在同一个抽象步骤分组内建立，跨抽象步骤的依赖关系
  未实现（例如"备菜"阶段某个中间产物被"烹调"阶段直接引用时，不会自动
  建立跨阶段依赖边）。
