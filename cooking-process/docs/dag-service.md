# Recipe2DAG - 基于图的静态烹饪工艺流程构建系统

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://python.org)
[![React](https://img.shields.io/badge/React-18.2-61DAFB.svg)](https://react.dev)
[![Flask](https://img.shields.io/badge/Flask-2.3.3-000000.svg)](https://flask.palletsprojects.com)

本项目是一个基于大语言模型的全栈应用系统，能够从自然语言菜谱中自动提取实体和关系，并构建成有向无环图（DAG）进行可视化展示。

## 系统架构

```
┌─────────────────┐         ┌─────────────────┐
│   前端 (React)   │ ←────→ │  后端 (Flask)   │
│                 │  HTTP   │                 │
│  - 菜谱输入     │         │  - 实体抽取     │
│  - DAG 可视化   │         │  - 关系识别     │
│  - 状态展示     │         │  - 图构建       │
└─────────────────┘         └─────────────────┘
                                    ↓
                            ┌─────────────────┐
                            │  LLM (OpenAI)   │
                            └─────────────────┘
```

## 功能特点

- **智能实体提取**：从菜谱中识别食材、调料、烹饪动作、工具等 10 种实体类型
- **关系抽取**：分析实体间的序列、条件、使用、生成等 6 种关系类型
- **DAG 构建与可视化**：将实体和关系构建为有向无环图，生成高质量 PNG 图片（300 DPI）
- **DAG 验证与修正工作流**：使用 VL 模型对 DAG 进行逻辑审查并自动修正
- **批量处理**：支持处理单个文件或整个目录的菜谱数据
- **实验评估系统**：包含准确率、召回率、F1 等指标的完整评估框架
- **RESTful API**：提供 Web API 接口，支持外部系统调用
- **现代化前端**：基于 React + Tailwind CSS 的响应式界面

## 项目结构

```
second-paper/
├── backend/                         # 后端服务
│   ├── app.py                       # Flask 应用主程序
│   ├── config.py                    # 配置管理
│   ├── recipe_parser.py             # 菜谱解析器（集成 LLM）
│   ├── llm_manager.py              # 大模型管理器
│   ├── prompt_manager.py            # 提示词管理器
│   ├── dag_builder.py              # DAG 构建器和可视化
│   ├── validator.py                 # DAG 验证模块
│   ├── workflow_manager.py          # 工作流管理器
│   ├── prompts.json                 # LLM 提示词库
│   ├── requirements.txt             # 后端依赖
│   └── static/dag_images/           # 生成的 DAG 图片
├── frontend/                        # 前端应用
│   ├── src/
│   │   ├── components/              # React 组件
│   │   │   ├── RecipeInput.jsx
│   │   │   ├── ProcessingIndicator.jsx
│   │   │   ├── DAGVisualization.jsx
│   │   │   └── StatusBar.jsx
│   │   ├── services/api.js          # API 服务
│   │   ├── App.js
│   │   └── index.js
│   ├── package.json
│   └── tailwind.config.js
├── data/                            # 数据目录
│   ├── raw/                         # 分离后的单菜谱文件
│   └── gold/                        # 标注数据（金标准）
├── exp/                             # 实验评估目录
│   ├── eval/                        # 评估模块
│   └── outputs/                     # 实验输出
├── output/                          # 批量处理输出
├── batch_process_recipes.py         # 批量处理菜谱脚本
└── batch_recipe_to_dag.py           # 批量生成 DAG 图脚本
```

## 快速开始

### 环境要求

- Python 3.8+
- Node.js 14+
- Graphviz（用于 DAG 可视化）

### 后端安装

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate
# Linux/macOS
source venv/bin/activate

pip install -r requirements.txt
```

安装 Graphviz：
- Windows：从 [Graphviz 官网](https://graphviz.org/download/) 下载安装
- Linux：`sudo apt-get install graphviz`
- macOS：`brew install graphviz`

### 前端安装

```bash
cd frontend
npm install
```

### 配置

在 `backend/` 目录下创建 `.env` 文件：

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4
LLM_PROVIDER=openai
```

### 启动服务

```bash
# 启动后端（在 backend/ 目录下）
python app.py

# 启动前端（在 frontend/ 目录下）
npm start
```

后端运行在 `http://localhost:5000`，前端运行在 `http://localhost:3000`。

## 使用方法

### Web 界面

1. 在输入框中输入菜谱文本
2. 点击"生成 DAG 图"
3. 等待系统处理完成
4. 查看生成的 DAG 可视化图，支持下载

### 命令行 - 批量处理

```bash
# 批量处理菜谱
python batch_process_recipes.py --input data/ --output output/

# 批量生成 DAG 图
python batch_recipe_to_dag.py --data-dir output/ --output-dir output/

# 处理单个菜谱
python batch_recipe_to_dag.py --recipe output/1_番茄炒蛋_extraction.json
```

### DAG 验证与修正工作流

系统支持 5 步工作流：抽取食谱 → 生成 DAG → 验证 DAG → 修正抽取 → 重新生成 DAG。

```bash
# 处理单个食谱
python recipe_validation_workflow.py --recipe data/recipe.json

# 批量处理
python recipe_validation_workflow.py --input-dir data/
```

## API 接口

| 方法 | 端点 | 说明 |
|------|------|------|
| `POST` | `/api/parse-recipe` | 解析菜谱并生成 DAG |
| `POST` | `/api/generate-dag` | 根据实体和关系生成 DAG 图 |
| `POST` | `/api/batch-process` | 批量处理菜谱 |
| `GET` | `/api/dag-image/<filename>` | 获取 DAG 图片 |
| `GET` | `/api/health` | 健康检查 |

### 请求示例

```bash
curl -X POST http://localhost:5000/api/parse-recipe \
  -H "Content-Type: application/json" \
  -d '{"recipe_text": "番茄炒蛋的做法：1. 鸡蛋打散；2. 番茄切块；3. 热锅炒蛋..."}'
```

## 实体与关系类型

### 实体类型

| 类型 | 描述 | 颜色 | 形状 |
|------|------|------|------|
| **Food** | 食材 | #96CEB4 | circle |
| **Cond** | 调料 | #45B7D1 | circle |
| **Tool** | 烹饪工具 | #4ECDC4 | square |
| **ChefAct** | 厨师动作 | #DDA0DD | rectangle |
| **ToolAct** | 工具动作 | #FF6B6B | diamond |
| **State** | 食材状态 | #FFEAA7 | ellipse |
| **Quant** | 数量 | #98D8C8 | parallelogram |
| **Dur** | 持续时间 | #F7DC6F | parallelogram |
| **Temp** | 温度 | #85C1E2 | parallelogram |
| **Appr** | 外观 | #F8B739 | hexagon |

### 关系类型

| 类型 | 描述 | 颜色 | 样式 |
|------|------|------|------|
| **Seq** | 顺序关系 | #34495E | solid |
| **Cond** | 条件关系 | #E74C3C | dashed |
| **Use** | 使用关系 | #3498DB | solid |
| **Attr** | 属性关系 | #9B59B6 | solid |
| **Handle** | 处理关系 | #27AE60 | solid |
| **Gen** | 生成关系 | #F39C12 | solid |

## 实验评估

```bash
# 运行评估
python exp/eval/evaluator.py

# 生成文本报告
python exp/eval/simple_report.py

# 生成可视化（需要 matplotlib）
python exp/eval/visualize_results.py
```

评估指标包括准确率（Precision）、召回率（Recall）和 F1 分数，支持整体、按类型和按菜谱三种粒度。

## 故障排除

| 问题 | 解决方案 |
|------|----------|
| Graphviz 错误 | 确保已安装 Graphviz 并添加到系统 PATH |
| OpenAI API 错误 | 检查 API 密钥和配额 |
| 中文显示乱码 | 确保系统安装了中文字体（如微软雅黑） |
| 前端无法连接后端 | 确保后端已启动，检查端口配置 |
| DAG 图片生成失败 | 安装 graphviz Python 包：`pip install graphviz` |

## 技术栈

**后端**：Python / Flask / OpenAI API / NetworkX / Graphviz

**前端**：React 18 / Tailwind CSS / Axios

## 许可证

MIT License
