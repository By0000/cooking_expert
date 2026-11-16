# Cooking Process Pipeline

基于 LLM 的中文菜谱三阶段处理流水线，将模糊的菜谱文本转化为结构化的可执行烹饪指令。

## 项目概述

本项目构建了一条完整的菜谱处理流水线，分为三个阶段：

| 阶段 | 服务 | 功能 | 端口 |
|------|------|------|------|
| 1 | **recipe** | 菜谱细化 —— 补全食材形状、火候温度、烹饪时长、调料用量等缺失信息 | 5001 |
| 2 | **dag** | DAG 生成 —— 提取实体与关系，构建有向无环图（DAG）并可视化 | 5002 |
| 3 | **instruct** | 指令生成 —— 资源约束调度，生成可执行的函数调用式 DSL 指令 | 5003 |

统一前端运行在端口 **3000**，提供四种操作模式（单阶段 / 全流程）。

## 系统架构

```
模糊菜谱文本
    │
    ▼
┌──────────────────────┐
│  Stage 1: 菜谱细化    │  LLM 分类 + 多任务预测（形状/温度/时长/用量）
│  backend/services/   │  → 输出：精细化菜谱
│  recipe              │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Stage 2: DAG 生成    │  LLM 实体关系抽取 + NetworkX 图构建 + Graphviz 可视化
│  backend/services/   │  → 输出：DAG 数据结构 + 可视化图片
│  dag                 │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Stage 3: 指令生成    │  资源约束 Kahn 拓扑排序 + 贪心调度 + DSL 序列生成
│  backend/services/   │  → 输出：可执行指令序列
│  instruct            │
└──────────────────────┘
```

## 技术栈

**后端：**
- Python 3.8+ / Flask
- LangChain + DashScope SDK（Stage 1，通义千问）
- OpenAI Python SDK（Stage 2，支持自定义端点）
- NetworkX + Graphviz（DAG 构建与可视化）

**前端：**
- React 19 + TypeScript + Vite
- Ant Design 6（UI 组件库）

**算法：**
- 多标签任务分类（Stage 1）
- 资源约束 Kahn 拓扑排序 + 贪心装箱调度（Stage 3）

## 项目结构

```
cooking-process/
├── frontend/                  # React + TypeScript 统一前端
│   ├── src/
│   │   ├── components/
│   │   │   ├── recipe2cooking/    # 菜谱细化界面
│   │   │   ├── cooking2dag/       # DAG 生成与可视化界面
│   │   │   ├── dag2instruction/   # 指令生成与调度可视化界面
│   │   │   └── fullpipeline/      # 全流程串联界面
│   │   └── services/api.ts        # 统一 API 客户端
│   └── vite.config.ts             # Vite 代理配置
│
├── backend/                   # 所有后端代码
│   ├── services/
│   │   ├── recipe/            # Stage 1 Flask 服务（port 5001）
│   │   │   ├── app.py             # API 入口（SSE 流式）
│   │   │   ├── core/              # 菜谱格式化、任务分类
│   │   │   ├── tasks/             # 预测任务（形状/温度/时长/用量）
│   │   │   └── requirements.txt
│   │   ├── dag/               # Stage 2 Flask 服务（port 5002）
│   │   │   ├── app.py             # API 入口
│   │   │   ├── recipe_parser.py   # LLM 实体关系抽取
│   │   │   ├── dag_builder.py     # DAG 构建与可视化
│   │   │   └── requirements.txt
│   │   └── instruct/          # Stage 3 Flask 服务（port 5003）
│   │       ├── run.py             # 启动入口
│   │       ├── api/               # Flask 蓝图路由 + 服务层
│   │       ├── src/               # 调度器 + DSL 序列生成
│   │       └── requirements.txt
│   └── shared/                # 公共工具库
│       ├── config.py              # 统一 .env 读取
│       ├── logging_setup.py       # 统一日志配置
│       └── json_utils.py          # JSON 安全解析
│
├── data/                      # 共享数据目录
│   ├── raw/                       # 原始菜谱数据
│   ├── gold/                      # 黄金标准标注数据
│   └── outputs/                   # 运行产物（DAG 图片、调度结果等）
│
├── docs/                      # 详细文档
│   ├── recipe-service.md
│   ├── dag-service.md
│   └── instruct-service.md
│
├── tests/                     # 测试目录
├── docker-compose.yml         # Docker 编排
├── .env.example               # 环境变量模板
├── start.py                   # 一键启动脚本
└── README.md
```

## 快速开始

### 环境要求

- Python 3.8+
- Node.js 18+
- [Graphviz](https://graphviz.org/download/)（Stage 2 DAG 可视化需要）

### 1. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入 API Key
```

### 2. 安装后端依赖（各服务独立 venv）

```bash
# Stage 1
cd backend/services/recipe
python -m venv venv
venv\Scripts\pip install -r requirements.txt

# Stage 2
cd backend/services/dag
python -m venv venv
venv\Scripts\pip install -r requirements.txt

# Stage 3
cd backend/services/instruct
python -m venv venv
venv\Scripts\pip install -r requirements.txt
```

### 3. 安装前端依赖

```bash
cd frontend
npm install
```

### 4. 一键启动

```bash
python start.py
```

此脚本自动启动三个后端服务（5001/5002/5003）和前端开发服务器（3000）。

### 分别启动

<details>
<summary>Stage 1: recipe（菜谱细化）</summary>

```bash
cd backend/services/recipe
venv\Scripts\python app.py
```

</details>

<details>
<summary>Stage 2: dag（DAG 生成）</summary>

```bash
cd backend/services/dag
venv\Scripts\python app.py
```

</details>

<details>
<summary>Stage 3: instruct（指令生成）</summary>

```bash
cd backend/services/instruct
venv\Scripts\python run.py
```

</details>

<details>
<summary>前端</summary>

```bash
cd frontend
npm run dev
```

</details>

## 功能演示

### Stage 1 — 菜谱细化

输入模糊菜谱：
> 将青菜洗净，蒜切片。锅中放油烧热，放入蒜片爆香，加入青菜翻炒，加盐调味出锅。

输出精细化菜谱（LLM 自动补全温度、时长、用量等）：
> 1. 将青菜**逐叶掰开**洗净，蒜切成**3毫米厚的片**。
> 2. 锅中倒入**20ml食用油**，**中大火**加热至**七成热（约200°C）**。
> 3. 放入蒜片爆香**约15秒**，加入青菜**大火翻炒2-3分钟**。
> 4. 加入**3克盐**调味，翻炒均匀后出锅。

### Stage 2 — DAG 生成

从菜谱文本中提取 10 类实体（食材、调料、工具、厨师动作等）和 6 类关系（时序、条件、使用、属性等），构建 DAG 并可视化。

### Stage 3 — 指令生成

基于资源约束对 DAG 进行调度，生成可执行的 DSL 指令序列：

```python
recipe = sequence([
    parallel([
        wash("青菜"),
        cut("蒜", "slice", "medium"),
        heat("炒锅", "medium_high")
    ]),
    add("炒锅", "食用油", "20ml"),
    add("炒锅", "蒜", "all"),
    process("炒锅", "stir_fry", "15s"),
    add("炒锅", "青菜", "all"),
    process("炒锅", "stir_fry", "2-3min"),
    add("炒锅", "盐", "3g"),
    serve("盘子", "青菜")
])
```

## API 接口

| 阶段 | 方法 | 路径 | 说明 |
|------|------|------|------|
| Stage 1 | POST | `/api/r2c/process` | 菜谱细化（SSE 流式输出） |
| Stage 1 | GET  | `/api/r2c/health` | 健康检查 |
| Stage 2 | POST | `/api/c2d/parse-recipe` | DAG 生成 |
| Stage 2 | GET  | `/api/c2d/health` | 健康检查 |
| Stage 3 | POST | `/api/d2i/v1/pipeline/full` | 全流程（预处理+调度+序列生成） |
| Stage 3 | POST | `/api/d2i/v1/pipeline/preprocess` | 仅预处理 |
| Stage 3 | POST | `/api/d2i/v1/pipeline/schedule` | 仅调度 |
| Stage 3 | GET  | `/api/d2i/v1/pipeline/health` | 健康检查 |

统一前端通过 Vite 代理转发请求至各后端服务（`/api/r2c` → 5001，`/api/c2d` → 5002，`/api/d2i` → 5003）。

## 环境变量

参考 `.env.example`，创建根目录 `.env` 文件：

| 变量名 | 必需 | 说明 |
|--------|------|------|
| `DASHSCOPE_API_KEY` | Stage 1 | 阿里云通义千问 API Key |
| `OPENAI_API_KEY` | Stage 2 | OpenAI 兼容 API Key |
| `OPENAI_BASE_URL` | Stage 2（可选） | 自定义 LLM API 端点 |
| `OPENAI_MODEL` | Stage 2（可选） | 模型名称，默认 `qwen-max` |

## 各服务详细文档

- [docs/recipe-service.md](docs/recipe-service.md) — 菜谱细化服务
- [docs/dag-service.md](docs/dag-service.md) — DAG 生成服务
- [docs/instruct-service.md](docs/instruct-service.md) — 指令生成服务

## License

MIT
