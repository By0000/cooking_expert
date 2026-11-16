<div align="center">

# Recipe DAG 转换与调度工具

**烹饪食谱数据处理与任务调度工具链**

[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.3-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)](https://vitejs.dev/)
[![License](https://img.shields.io/badge/License-All%20Rights%20Reserved-red)]()

[功能特性](#-功能特性) · [快速开始](#-快速开始) · [使用方法](#-使用方法) · [API 参考](#-rest-api-参考) · [数据格式](#-数据格式说明) · [项目结构](#-项目结构)

</div>

---

## 项目概述

本项目是一个专门用于烹饪食谱数据处理和任务调度的工具链，支持从原始食谱 DAG 到最终可执行函数指令的完整转换流程。本项目是硕士论文研究的一部分，专注于烹饪过程的结构化表示、食谱知识的自动抽取与转换、面向并行执行的任务调度优化以及资源约束下的调度算法研究。

### 数据转换流程

```
raw_dag_v1 (原始数据)
    ↓  [预处理模块]
sched_dag_v1 (调度就绪 DAG)
    ↓  [调度模块]
schedule_exec_v1 (可执行方案)
    ↓  [序列生成模块]
函数指令文本 (DSL)
```

**示例输出：**

```python
*sequence([
    *parallel([
        wash("小青菜"),
        cut("蒜", "片", "中等"),
        heat("锅", "中火")
    ]),
    add("锅", "食用油", "15ml"),
    process("锅", "翻炒", "10秒"),
    ...
])
```

---

## ✨ 功能特性

### 预处理模块（raw_dag_v1 → sched_dag_v1）

- **动作节点提取**：从原始实体中提取厨师操作（ChefAct）作为动作节点
- **依赖关系构建**：基于时序关系（Seq）和状态处理关系（GenStateHandle）构建动作间的依赖边
- **资源需求推断**：结合显式资源使用（Use）和动作模板库，自动推断每个动作所需资源
- **参数绑定**：智能识别动作的操作对象（食材、调料）、操作目标（中间状态）和操作条件（温度、时长）
- **入度计算**：为调度算法提供初始入度信息

### 调度模块（sched_dag_v1 → schedule_exec_v1）

- **资源约束调度**：支持执行机构约束（M）和工具约束（K）的双重约束
- **拓扑排序**：基于 Kahn 算法的 DAG 拓扑排序
- **贪心装箱**：在满足约束条件下最大化每个 block 的并行度
- **错误诊断**：提供详细的资源死锁诊断信息

### 序列生成模块（schedule_exec_v1 + sched_dag_v1 → 函数指令）

- **动作到函数映射**：将中文动作名映射到英文函数名（洗净→wash，切片→cut，翻炒→process等）
- **工具推断**：根据资源需求自动推断函数的 tool 参数
- **参数绑定**：将动作的 args 转换为函数调用的参数列表
- **并行结构生成**：自动生成 `*parallel([...])` 和 `*sequence([...])` 嵌套结构

### Web 界面

- **Flask REST API**：提供完整的流水线处理接口
- **React 可视化界面**：交互式 Web 界面，支持数据输入、调度方案可视化和函数指令预览

---

## 🚀 快速开始

### 环境要求

| 依赖 | 版本要求 |
|------|---------|
| Python | 3.8+ |
| Node.js | 18+ |
| npm | 随 Node.js 安装 |

### 安装

1. **克隆仓库**

    ```bash
    git clone <repository-url>
    cd third-paper
    ```

2. **安装后端依赖**

    ```bash
    python -m venv venv

    # Windows
    ./venv/Scripts/pip install -r requirements.txt

    # Linux/macOS
    source venv/bin/activate && pip install -r requirements.txt
    ```

3. **安装前端依赖**（可选，如需使用 Web 界面）

    ```bash
    cd frontend
    npm install
    cd ..
    ```

### 启动服务

**启动后端服务：**

```bash
# Windows
./venv/Scripts/python.exe -m api.app

# Linux/macOS
source venv/bin/activate && python -m api.app
```

**启动前端服务：**

```bash
cd frontend
npm run dev
```

启动后访问 http://localhost:5173 使用 Web 界面。

---

## 📖 使用方法

### 命令行接口

#### 1. 预处理：raw_dag_v1 → sched_dag_v1

```bash
python -m src.cli preprocess \
  --input <输入文件路径> \
  --output <输出文件路径>
```

<details>
<summary>示例</summary>

```bash
python -m src.cli preprocess \
  --input "gold_data/0_清炒青菜_raw_dag.json" \
  --output "outputs/qingchao_sched_dag.json"
```

</details>

#### 2. 调度：sched_dag_v1 → schedule_exec_v1

```bash
python -m src.cli schedule \
  --input <输入文件路径> \
  --output <输出文件路径> \
  --M <执行机构约束> \
  --K <工具约束JSON>
```

**参数说明：**

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--M` | 每个 block 内最多可并行执行的动作数量 | `3` |
| `--K` | 工具容量上限的 JSON 字符串 | `{"锅": 1, "铲子": 1, "刀": 1, "砧板": 1, "盆": 1}` |

<details>
<summary>示例</summary>

```bash
# 使用默认约束
python -m src.cli schedule \
  --input "outputs/qingchao_sched_dag.json" \
  --output "outputs/qingchao_schedule.json"

# 自定义约束
python -m src.cli schedule \
  --input "outputs/qingchao_sched_dag.json" \
  --output "outputs/qingchao_schedule.json" \
  --M 5 \
  --K '{"锅": 2, "铲子": 2, "刀": 2, "砧板": 2, "盆": 2}'
```

</details>

#### 3. 序列生成：schedule_exec_v1 + sched_dag_v1 → 函数指令

```bash
python src/generate_sequence.py \
  <sched_dag_path> \
  <schedule_exec_path> \
  <output_txt_path>
```

<details>
<summary>示例</summary>

```bash
python src/generate_sequence.py \
  "data/outputs/sched_dag.json" \
  "data/outputs/schedule.json" \
  "data/outputs/sequence.txt"
```

</details>

### Python API

#### 预处理 API

```python
from data.preprocess import preprocess_raw_dag
from src.io_utils import load_json, save_json

# 加载原始数据
raw = load_json("gold_data/0_清炒青菜_raw_dag.json")

# 执行预处理
sched_dag = preprocess_raw_dag(raw)

# 保存结果
save_json(sched_dag, "outputs/sched_dag.json", inline_fields={"action_nodes", "deps"})
```

#### 调度 API

```python
from src.scheduler import schedule_dag, compute_schedule_stats
from src.io_utils import load_json, save_json

# 加载调度就绪数据
sched_dag = load_json("outputs/sched_dag.json")

# 执行调度
M = 3  # 执行机构约束
K = {"锅": 1, "铲子": 1, "刀": 1, "砧板": 1, "盆": 1}  # 工具约束
schedule = schedule_dag(sched_dag, M=M, K=K)

# 保存结果
save_json(schedule, "outputs/schedule.json")

# 计算统计信息
stats = compute_schedule_stats(schedule)
print(f"总 Block 数量: {stats['total_blocks']}")
print(f"总动作数量: {stats['total_actions']}")
print(f"最大并行度: {stats['max_parallelism']}")
```

#### 序列生成 API

```python
from src.generate_sequence import generate_sequence

# 生成序列文本
generate_sequence(
    sched_dag_path="data/outputs/sched_dag.json",
    schedule_exec_path="data/outputs/schedule.json",
    output_txt_path="data/outputs/sequence.txt"
)
```

---

## 🔌 REST API 参考

后端服务启动后（默认 `http://localhost:5000`），可使用以下 API 端点：

| 端点 | 方法 | 功能 |
|------|------|------|
| `/api/v1/pipeline/health` | `GET` | 健康检查 |
| `/api/v1/pipeline/preprocess` | `POST` | raw_dag_v1 → sched_dag_v1 |
| `/api/v1/pipeline/schedule` | `POST` | sched_dag_v1 → schedule_exec_v1 |
| `/api/v1/pipeline/sequence` | `POST` | schedule_exec_v1 + sched_dag_v1 → 函数指令 |
| `/api/v1/pipeline/full` | `POST` | 完整流水线（一步到位） |

### 请求示例

```bash
curl -X POST http://localhost:5000/api/v1/pipeline/full \
  -H "Content-Type: application/json" \
  -d '{"raw_dag": {...}, "constraints": {"M": 3}}'
```

---

## 📊 数据格式说明

### 输入格式：raw_dag_v1

输入数据包含两类核心元素：

#### Entities（实体）

| 类型 | 说明 | 示例 |
|------|------|------|
| `ChefAct` | 厨师动作 | "洗净"、"切片"、"翻炒" |
| `Food` | 食材 | "青菜"、"蒜" |
| `Cond` | 调料 | "食用油"、"盐" |
| `State` | 中间状态 | "切片的蒜"、"炒好的青菜" |
| `Temp` | 温度条件 | "大火"、"180℃" |
| `Dur` | 时长条件 | "2分钟"、"10秒" |
| `Quant` | 数量描述 | "15ml"、"3g" |
| `Tool` | 工具 | "刀"、"锅"、"铲子" |
| `Container` | 容器 | "盆"、"碗" |

#### Relationships（关系）

| 类型 | 说明 | 示例 |
|------|------|------|
| `Seq` | 时序关系 | "洗净" → "切片" |
| `Use` | 资源使用 | "翻炒" 使用 "锅" |
| `Gen` | 状态生成 | "切片" 生成 "切片的蒜" |
| `Handle` | 状态处理 | "放入" 处理 "切片的蒜" |
| `Cond` | 条件关联 | "加热" 在 "180℃" 下 |
| `Attr` | 属性绑定 | "食用油" 属性 "15ml" |

---

## 📁 项目结构

```
third-paper/
├── api/                              # Flask 后端 API
│   ├── app.py                        #   Flask 应用入口
│   ├── routes/
│   │   ├── pipeline.py               #   流水线路由
│   │   └── experiments.py            #   实验管理（预留）
│   └── services/
│       └── pipeline_service.py       #   流水线服务（封装核心模块）
│
├── frontend/                         # React 前端
│   ├── src/
│   │   ├── components/               #   React 组件
│   │   │   ├── PipelineInput.tsx     #     输入面板
│   │   │   ├── ScheduleVisualizer.tsx#     调度方案可视化
│   │   │   ├── SequenceViewer.tsx    #     函数指令展示
│   │   │   └── StatsPanel.tsx        #     统计信息
│   │   ├── services/
│   │   │   └── api.ts                #   API 调用封装
│   │   ├── types/
│   │   │   └── pipeline.ts           #   TypeScript 类型定义
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
│
├── src/                              # 核心算法源代码
│   ├── cli.py                        #   命令行入口
│   ├── io_utils.py                   #   JSON 读写工具
│   ├── scheduler.py                  #   调度算法模块
│   └── generate_sequence.py          #   序列生成模块
│
├── data/                             # 预处理模块
│   └── preprocess.py                 #   预处理核心逻辑
│
├── config/                           # 配置文件
│   ├── template_lib.json             #   动作模板库
│   ├── function_define.txt           #   函数定义说明
│   └── data_schema/                  #   数据格式定义（JSON Schema）
│
├── gold_data/                        # 标准答案数据（测试用）
│   ├── 0_清炒青菜_raw_dag.json
│   ├── 0_清炒青菜_sched_dag.json
│   ├── 0_清炒青菜_sched_dag_schedule_exec.json
│   └── 0_清炒青菜_函数指令.txt
│
├── outputs/                          # 输出目录
│   ├── schedules/                    #   调度结果
│   └── logs/                         #   API 日志
│
├── prompt/                           # 任务说明文档
├── requirements.txt                  # Python 依赖
└── README.md
```

---

## ⚙️ 技术细节

### 设计原则

| 原则 | 说明 |
|------|------|
| 确定性 | 所有选择策略使用排序后取最小，保证相同输入产生相同输出 |
| 可扩展性 | 模板库可配置，调度算法模块化，便于添加新功能 |
| 最小化输出 | 仅输出调度所需的最小信息集 |
| 类型安全 | 使用 JSON Schema 和 TypeScript 进行格式验证 |
| 错误友好 | 提供详细的错误诊断和修复建议 |

### 性能

| 模块 | 时间复杂度 | 空间复杂度 |
|------|-----------|-----------|
| 预处理 | O(N + M) | O(N) |
| 调度 | O(V² + E) | O(V + E) |

> 其中 N = 实体数，M = 关系数，V = 动作数，E = 依赖边数

---

## ❓ 常见问题

<details>
<summary><strong>如何启动 Web 服务？</strong></summary>

```bash
# 终端 1：启动后端
./venv/Scripts/python.exe -m api.app

# 终端 2：启动前端
cd frontend
npm run dev
```

然后访问 http://localhost:5173

</details>

<details>
<summary><strong>如何添加新的动作模板？</strong></summary>

编辑 `config/template_lib.json`，添加新的动作-资源映射：

```json
{
  "新动作名称": {"资源A": 1, "资源B": 2}
}
```

</details>

<details>
<summary><strong>如何调整调度约束？</strong></summary>

在 Web 界面中调整 M 和 K 参数，或通过 API/命令行传递 `--M` 和 `--K` 参数。

</details>

<details>
<summary><strong>如何处理资源死锁？</strong></summary>

当出现资源死锁异常时，系统会提供详细的诊断信息：

1. 查看哪些动作缺少哪些工具
2. 检查当前的工具容量 K 是否合理
3. 验证动作的资源需求 req 是否正确
4. 考虑增大 K 或修改动作模板库

</details>

---

## 📄 许可证

本项目为学术研究项目，保留所有权利。

---

## 📮 联系方式

如有问题或建议，请提交 [Issue](../../issues) 或 [Pull Request](../../pulls)。
