# CulinaryMaster

对外部系统对接请先阅读 [内部接口对接说明](docs/internal-api.md)。其中包含服务地址、请求/响应契约、青椒炒肉丝精细化菜谱示例、未完成接口边界，以及可运行的 `npm run test:internal-api` 客户端契约测试。

烹饪流程管理前端。首页的“一键启动本地服务”按钮会启动本机菜谱细化服务（5001）、工艺/图谱服务（8003），并检查/尝试启动 Neo4j（7687）。前端本身通过 Vite 开发服务器运行。

## 当前重构状态

当前版本已完成 CulinaryMaster 重构第三阶段：用户端与管理端分离，管理端资源库集中在 `src/pages/Admin/`，用户端处理流程集中在 `src/pages/User/`。既有后端接口、Neo4j 数据结构、localStorage key 和业务 API 调用方式保持不变。

管理端提供以下资源台账功能：

- 菜谱库：批量导入 JSON/TXT、菜系筛选、统计面板、编辑和删除。
- 视频库：视频上传与菜谱关联、预览、分析状态和资源维护。
- 工艺文件库：工艺查看、下载、发布/归档、版本列表与状态维护。
- 设备库：设备状态监控、能力标识管理、设备编辑和本地状态统计。

用户端负责从菜谱录入、视频精细化到流程图、工艺生成和执行任务的业务流程；管理端负责资源浏览、检索、状态、版本与 CRUD。两端仅通过共享资源存储和共享组件协作，不直接互相跳转；首页是进入任一端的中性入口，各端可返回首页。删除操作使用统一确认对话框；资源修改默认保存在当前浏览器本地，不代表真实设备通信。

## 前端目录概览

```text
src/
├── components/Layout/       # 首页、用户端、管理端布局
├── components/Processing/   # 流程图、进度和工艺展示组件
├── pages/Home/              # 总入口首页
├── pages/User/              # 视频转菜谱、流程图、工艺生成等用户功能
├── pages/Admin/             # 菜谱、视频、工艺文件和设备资源库
├── services/                # 本地存储、内部 API、模拟事件和执行任务服务
└── types/                   # 业务类型与统一路由类型
```

保留的 `PagesPipeline.tsx` 仍被用户端视频处理和工艺文件库复用，属于兼容业务实现，不应在未迁移依赖前删除。

## 用户端流程页

菜谱转流程图页将输入与菜谱食材、步骤预览放在上层，流程图和后续导航放在下层。流程图支持放大查看、缩放、拖拽平移、复位和下载；没有可用 SVG 时，放大入口会禁用。菜谱转工艺页也采用上下分层：上层选择菜谱和设备并查看步骤，下层展示机械臂工艺、微蒸烤工作流或空态；窄屏时输入区改为单列并保持在输出区之前。

## 环境要求

- Windows、Node.js 与 npm
- Miniconda（或 Anaconda）
- 同一工作区根目录下的三个同级项目：
  - `CulinaryMaster`
  - `cooking-process\backend\services\recipe`
  - `20260707-cooking-v3\cooking`

当前工作区根目录为 `D:\work\cooking-code`。三个项目整体移动到其他目录时无需修改启动器；它默认按上述同级关系定位后端。如果目录关系不同，请参阅“自定义后端目录”。

## 创建 Conda 环境并安装依赖

在 Miniconda Prompt（命令提示符）中执行：

```bat
conda create -n culinary-master python=3.11 -y
conda activate culinary-master
python -m pip install --upgrade pip
cd /d D:\work\cooking-code
python -m pip install -r "cooking-process\backend\services\recipe\requirements.txt"
python -m pip install -r "20260707-cooking-v3\cooking\requirements.txt"
```

这两个 `requirements.txt` 分别安装 5001 和 8003 服务的 Python 依赖。启动时两个服务共用此 Conda 环境。

## 启动项目

每次新开 Miniconda Prompt 后，激活环境、指定当前 Conda 环境的 Python 解释器，再启动前端：

```bat
conda activate culinary-master
set CULINARY_PYTHON_EXECUTABLE=%CONDA_PREFIX%\python.exe
cd /d D:\work\cooking-code\CulinaryMaster
npm install
npm run dev
```

`npm install` 只需在首次安装前端依赖或依赖有变更时运行。Vite 启动后，在浏览器打开终端显示的本地地址，进入首页点击“一键启动本地服务”。请保持该终端窗口开启；关闭 Vite 时，它会停止由启动器创建的后端进程。

PowerShell 用户使用以下命令（环境变量仅在当前窗口有效）：

```powershell
conda activate culinary-master
$env:CULINARY_PYTHON_EXECUTABLE = "$env:CONDA_PREFIX\python.exe"
Set-Location "D:\work\cooking-code\CulinaryMaster"
npm install
npm run dev
```

## 本地密钥与 API 配置

首次配置时，在项目根目录将 `local-secrets.example.json` 复制为 `local-secrets.json`，然后编辑新文件。PowerShell 可运行：

```powershell
Copy-Item local-secrets.example.json local-secrets.json
notepad local-secrets.json
```

在 `recipe_refinement.provider` 选择 `tongyi` 或 `deepseek`，并在 `recipe_refinement.api_key` 填写所选服务商的 API Key。模型名可留空以使用默认模型（通义 `qwen-max`、DeepSeek `deepseek-chat`）。Neo4j 密码填写在 `neo4j.password`；如果需要启动独立安装目录中的 Neo4j，可将目录填写在 `neo4j.home`：

```json
{
  "recipe_refinement": {
    "provider": "deepseek",
    "model_name": "deepseek-chat",
    "api_key": "你的 DeepSeek API Key"
  },
  "neo4j": {
    "home": "D:/path/to/neo4j",
    "password": "你的 Neo4j 密码"
  },
  "llm": {
    "channels": {
      "channel-name-from-config": {
        "api_key": "对应模型 API Key"
      }
    }
  }
}
```

`llm.channels` 是可选项：只有工艺/图谱服务的 `config.json` 配置了对应模型通道时才填写；通道名必须与其配置一致。点击首页“一键启动本地服务”时，启动器会根据 `recipe_refinement.provider` 将 `api_key` 安全地放入菜谱服务对应的进程环境变量（通义为 `DASHSCOPE_API_KEY`，DeepSeek 为 `DEEPSEEK_API_KEY`），并传递所选模型名；密钥不会发送到浏览器。DeepSeek 使用 OpenAI 兼容接口。工艺/图谱服务会收到此密钥文件的路径，并从中读取 Neo4j 配置。

默认文件路径是项目根目录下的 `local-secrets.json`。如要存放到其他位置，可在启动 Vite 前通过 `CULINARY_LOCAL_SECRETS_FILE` 指定文件的完整路径。

命令提示符：

```bat
set RECIPE_LLM_PROVIDER=deepseek
set DEEPSEEK_API_KEY=你的_DeepSeek_API_Key
npm run dev
```

PowerShell：

```powershell
$env:RECIPE_LLM_PROVIDER = "deepseek"
$env:DEEPSEEK_API_KEY = "你的_DeepSeek_API_Key"
npm run dev
```

请勿将真实 API Key 或密码提交到代码仓库。`local-secrets.json` 已加入 Git 忽略；示例文件不含真实凭据。未配置时，相关服务可能启动，但菜谱精细化或 Neo4j 连接不可用。该配置面向本机开发使用，不要将含凭据的后端管理接口暴露给不可信网络。

## 自定义后端目录或 Python

启动器默认从 `CulinaryMaster` 的同级目录查找 `cooking-process` 和 `20260707-cooking-v3`。若实际目录不同，可在启动 Vite 前设置覆盖项。

命令提示符示例：

```bat
set CULINARY_RECIPE_SERVICE_DIR=D:\path\to\recipe
set CULINARY_PIPELINE_SERVICE_DIR=D:\path\to\cooking
set CULINARY_PYTHON_EXECUTABLE=%CONDA_PREFIX%\python.exe
npm run dev
```

PowerShell 示例：

```powershell
$env:CULINARY_RECIPE_SERVICE_DIR = "D:\path\to\recipe"
$env:CULINARY_PIPELINE_SERVICE_DIR = "D:\path\to\cooking"
$env:CULINARY_PYTHON_EXECUTABLE = "$env:CONDA_PREFIX\python.exe"
npm run dev
```

若分别在两个后端目录中创建名为 `venv` 的虚拟环境，启动器会自动优先使用各自环境中的 Python；否则使用 `CULINARY_PYTHON_EXECUTABLE` 或系统 `python`。

## 服务与限制

- 菜谱细化服务监听 `127.0.0.1:5001`；工艺/图谱服务监听 `127.0.0.1:8003`。
- 一键启动入口只在本机 Vite 开发服务器（`npm run dev`）中启用；生产构建或静态预览不能通过浏览器启动本机进程。
- Neo4j 已运行时启动器只检查连接；Windows 下也会尝试启动名为 `neo4j` 的服务。使用独立安装目录时，可设置 `CULINARY_NEO4J_HOME`，或在 `local-secrets.json` 的 `neo4j.home` 中填写目录；环境变量优先。Neo4j 不可用不会阻止 Python 服务启动；启动器不会修改或删除 Neo4j 数据。
- 停止按钮只停止由本启动器创建的进程，不会停止已有 Neo4j 服务。
- 服务启动失败时，请检查后端目录、对应 Python 依赖、端口占用，以及菜谱细化服务的 API Key。

## 前端构建与测试

```bash
npm run build
npm run test:internal-api
npm run test:graph-display
npm run test:recipe-graph
```

- `npm run build` 执行 TypeScript 项目检查并生成 Vite 生产构建。
- `test:internal-api` 检查内部服务请求、SSE 响应和错误契约。
- `test:graph-display` 检查图谱节点过滤及展开/收起逻辑。
- `test:recipe-graph` 检查菜名别名、显式图谱 ID 和菜系标签解析。

需要检查已启动的本地后端时，可另外运行：

```bash
npm run check:internal-services
```
