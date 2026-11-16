# CulinaryMaster 工作区

这是烹饪菜谱处理项目的总工作区。当前版本把前端、两个 FastAPI 后端、Neo4j 图数据库和测试输出放在同一个根目录下。

## 目录结构

```text
D:/work/cooking-code/
├── CulinaryMaster/                    # React + TypeScript 前端与本地启动器
├── cooking-process/
│   └── backend/services/recipe/       # 菜谱精细化 FastAPI 服务，默认 5001
├── 20260707-cooking-v3/
│   ├── cooking/                        # 工艺、图谱与 Auto_Recipe FastAPI 服务，默认 8003
│   └── Auto_Recipe/data/               # 流水线输入、精细化中间结果和实际输出
├── data/
│   ├── input/                          # 本工作区的输入测试文件
│   └── output/                         # 输出格式示例
└── README.md
```

前端的详细接口说明和配置说明见 [CulinaryMaster/README.md](CulinaryMaster/README.md) 与 [CulinaryMaster/docs/internal-api.md](CulinaryMaster/docs/internal-api.md)。`cooking-process/README.md` 介绍的是较早的多阶段项目结构；当前 CulinaryMaster 集成以这里记录的两个 FastAPI 服务（5001、8003）为准。

## 前端当前状态

CulinaryMaster 已完成第三阶段重构，首页、用户功能和管理功能现在使用独立布局与导航：

- 用户端包含视频转菜谱、菜谱转流程图、菜谱转工艺、智能问答和执行中心。
- 管理端包含菜谱库、视频库、工艺文件库和设备库，支持批量导入、资源关联、版本与状态管理。
- 管理端可以携带菜谱、视频、设备和工艺上下文跳转用户端继续处理。
- 面包屑、错误边界、加载状态和删除确认使用统一组件；用户端与管理端具有不同主题。

前端实现集中在 `CulinaryMaster/src/pages/User`、`CulinaryMaster/src/pages/Admin` 和 `CulinaryMaster/src/components`。详细模块说明及测试命令见 [CulinaryMaster/README.md](CulinaryMaster/README.md)，本次重构记录见 [工作记录/WORKLOG_2026-11-05.md](工作记录/WORKLOG_2026-11-05.md)。

## 处理链路

```text
前端上传（可选用 data/input 中的样例文件）
        │
        ▼
菜谱精细化服务（5001）
        │  精细化菜名、食材和步骤
        ▼
工艺/图谱服务（8003）
        │  结构化图谱、Neo4j 导入、SVG 渲染、工艺文件
        ▼
菜谱库 / 工艺文件库 / 执行中心
```

`data/input` 是供手动选择上传的测试样例目录，不会被后端自动监控。菜谱文件进入前端后，应先完成精细化并保存结果，再提交工艺流水线。流水线成功后会生成图谱 JSON、Neo4j 图谱、SVG 图和完整工艺文件。

## 环境要求

- Windows PowerShell 或 Miniconda Prompt
- Miniconda/Anaconda
- Node.js 与 npm
- Neo4j（本机服务或独立安装目录）
- 可用的 DeepSeek 或通义 API Key（需要执行 LLM 精细化时）

建议使用项目已记录的 Conda 环境：`culinary-master`，Python 版本为 3.11。

首次安装 Python 依赖：

```powershell
Set-Location "D:\work\cooking-code"
conda create -n culinary-master python=3.11 -y
conda activate culinary-master
python -m pip install --upgrade pip
python -m pip install -r "cooking-process\backend\services\recipe\requirements.txt"
python -m pip install -r "20260707-cooking-v3\cooking\requirements.txt"
```

首次安装前端依赖：

```powershell
Set-Location "D:\work\cooking-code\CulinaryMaster"
npm install
```

## 一键启动

每次打开新的 PowerShell 窗口时执行：

```powershell
conda activate culinary-master
$env:CULINARY_PYTHON_EXECUTABLE = "$env:CONDA_PREFIX\python.exe"
Set-Location "D:\work\cooking-code\CulinaryMaster"
npm run dev
```

然后打开 Vite 输出的本地地址，在首页点击“一键启动本地服务”。上传的原始文件和精细化结果由 8003 服务存入 `20260707-cooking-v3\Auto_Recipe\data` 对应目录。启动器会检查或启动：

| 服务 | 地址 | 用途 |
| --- | --- | --- |
| CulinaryMaster | Vite 输出地址 | 前端界面 |
| 菜谱精细化 | `http://127.0.0.1:5001` | FastAPI `/api/process`，SSE 精细化 |
| 工艺/图谱 | `http://127.0.0.1:8003` | FastAPI 工艺流水线、图谱与 SVG |
| Neo4j | `bolt://127.0.0.1:7687` | 图数据库 |

如果 Neo4j 没有作为 Windows 服务运行，可以在另一个 PowerShell 窗口中启动：

```powershell
Set-Location "Neo4j安装目录\bin"
.\neo4j.bat console
```

也可以在启动前设置 Neo4j 安装目录：

```powershell
$env:CULINARY_NEO4J_HOME = "D:\path\to\neo4j"
```

这里的目录应包含 `bin\neo4j.bat`。Neo4j 密码和 LLM 配置放在 `CulinaryMaster\local-secrets.json`，该文件只保存在本机，不要提交真实密钥。

## LLM 配置

复制模板并编辑本机配置：

```powershell
Set-Location "D:\work\cooking-code\CulinaryMaster"
Copy-Item local-secrets.example.json local-secrets.json
notepad local-secrets.json
```

至少配置以下内容：

```json
{
  "recipe_refinement": {
    "provider": "deepseek",
    "model_name": "deepseek-chat",
    "api_key": "你的 DeepSeek API Key"
  },
  "neo4j": {
    "password": "你的 Neo4j 密码"
  }
}
```

可选的 `llm.channels` 通道名必须与 `20260707-cooking-v3/cooking/config.json` 中的通道名完全一致。DeepSeek 使用 OpenAI 兼容接口；不要把 API Key 写入源码、测试文件或提交记录。

## 输出文件

实际流水线输出目录是：

```text
20260707-cooking-v3/Auto_Recipe/data/output/
```

常见文件命名如下：

| 文件 | 内容 |
| --- | --- |
| `dish_<菜名>_graph.json` | 图谱结构化数据：菜品、食材、L1 标签、阶段、抽象步骤和具体步骤 |
| `dish_<菜名>_graph.svg` | 从 Neo4j 图谱渲染出的 SVG 流程图 |
| `dish_<菜名>_process.md` | 完整工艺流程：食材、动作、时间和输入/输出状态 |

根目录的 `data/output` 是便于查看和对接的示例目录。目前包含：

- [dish_西红柿炒鸡蛋_graph.json](data/output/dish_西红柿炒鸡蛋_graph.json)
- [dish_西红柿炒鸡蛋_process.md](data/output/dish_西红柿炒鸡蛋_process.md)
- [data/output/README.md](data/output/README.md)

输入测试文件示例位于 [data/input/自动化测试_番茄鸡蛋.txt](data/input/自动化测试_番茄鸡蛋.txt)。

## 接口文档与检查

服务启动后可以打开 FastAPI 自动文档：

- `http://127.0.0.1:5001/docs`
- `http://127.0.0.1:8003/docs`

在 `CulinaryMaster` 目录执行前端构建和接口检查：

```powershell
Set-Location "D:\work\cooking-code\CulinaryMaster"
npm run build
npm run test:internal-api
npm run test:recipe-graph
npm run test:graph-display
npm run check:internal-services
```

`check:internal-services` 需要两个后端已经启动；如果 Neo4j 尚未启动，检查会提示图谱依赖不可用，但不会说明前端构建失败。

## 路径覆盖

默认启动器按本 README 的同级目录结构查找后端。如果目录被移动，可以在运行 `npm run dev` 前覆盖：

```powershell
$env:CULINARY_RECIPE_SERVICE_DIR = "D:\path\to\recipe"
$env:CULINARY_PIPELINE_SERVICE_DIR = "D:\path\to\cooking"
$env:CULINARY_LOCAL_SECRETS_FILE = "D:\path\to\local-secrets.json"
```

如需完整配置项、请求体和响应格式，请继续阅读 [CulinaryMaster/README.md](CulinaryMaster/README.md) 和 [CulinaryMaster/docs/internal-api.md](CulinaryMaster/docs/internal-api.md)。
