# Cooking V2：从零开始的安装与操作手册

这是一个把普通菜谱整理成标准工艺、再转换为设备执行工艺的系统。你可以在网页中查看菜谱，也可以通过“智能烹饪专家”用自然语言调用这些功能。

本文以 **Windows + PowerShell** 为例，项目目录使用 `D:\work\cook-code-v2`。如果你的目录不同，请把命令里的路径换成自己的路径。

第一次使用，按顺序阅读第 1～7 节；配置大模型后，再按第 8 节完成一次操作。遇到问题，可以直接查看第 12 节。

## 目录

1. [先了解系统需要什么](#1-先了解系统需要什么)
2. [准备 Python 和 Node.js](#2-准备-python-和-nodejs)
3. [安装项目依赖](#3-安装项目依赖)
4. [配置大模型：API Key 到底填在哪里](#4-配置大模型api-key-到底填在哪里)
5. [配置 Neo4j：可选](#5-配置-neo4j可选)
6. [检查配置文件是否写对](#6-检查配置文件是否写对)
7. [启动系统并打开网页](#7-启动系统并打开网页)
8. [第一次使用：一步一步操作](#8-第一次使用一步一步操作)
9. [看懂结果和状态](#9-看懂结果和状态)
10. [以后每天怎么启动、停止和重启](#10-以后每天怎么启动停止和重启)
11. [数据保存、备份和迁移](#11-数据保存备份和迁移)
12. [常见问题与处理方法](#12-常见问题与处理方法)
13. [进阶：接口、命令行和检查工具](#13-进阶接口命令行和检查工具)
14. [当前能力和验证范围](#14-当前能力和验证范围)

## 1. 先了解系统需要什么

### 1.1 系统由哪几部分组成

| 名称 | 用通俗的话解释 | 是否需要 |
| --- | --- | --- |
| 后端 FastAPI | 负责处理菜谱、保存结果、调用模型的程序 | 必须启动 |
| 前端 React/Vite | 浏览器里看到的工作台 | 需要安装并构建；开发方式下单独启动 |
| Python | 运行后端的环境 | 必须安装，3.11 或以上 |
| Node.js / npm | 安装和构建网页的工具，npm 随 Node.js 安装 | 必须安装，建议 Node.js 22.12 或以上的 LTS 版本 |
| SQLite | 保存菜谱和资产索引的本地数据库 | Python 自带，无须另外安装数据库服务器 |
| 大模型服务 | 让 Agent 理解自然语言、选择工具，也参与菜谱编译 | 真正的智能推理和新菜谱编译需要 |
| Neo4j | 可选的图数据库，用于同步菜谱知识图谱 | 可以暂时不安装 |

如果没有大模型，系统仍可以启动、浏览已经保存的菜谱，并使用有限的规则演示功能。但“能打开网页”不代表“真实大模型已经接通”。

### 1.2 先记住这三个地址

| 地址 | 用途 |
| --- | --- |
| `http://127.0.0.1:5173/` | 开发方式启动的工作台 |
| `http://127.0.0.1:8003/` | 前端构建后，由后端直接提供的工作台 |
| `http://127.0.0.1:8003/docs` | 后端接口文档，普通用户可以暂时不看 |

`127.0.0.1` 表示“这台电脑自己”。请在运行本项目的电脑上打开这些地址。默认配置不是部署到公网的方案。

### 1.3 命令应该怎么复制

本文标有 `powershell` 的代码，复制到 PowerShell 中执行；标有 `toml` 或 `json` 的代码，填写到对应文件或网页输入框中，**不要粘贴到 PowerShell 当命令运行**。

`#` 开头的文字是注释，用来解释命令。命令执行失败时，先阅读报错，再按本文排查，不要继续机械地执行后面的命令。

## 2. 准备 Python 和 Node.js

### 2.1 打开项目目录的终端

打开 Windows PowerShell，输入：

```powershell
cd D:\work\cook-code-v2
Get-Location
```

预期看到的路径是 `D:\work\cook-code-v2`。这个目录下应该能看到 `README.md`、`pyproject.toml`、`src`、`frontend` 和 `config`。

以后文中说“在项目根目录执行”，指的就是这个位置。

### 2.2 检查 Python

```powershell
python --version
```

应显示 `Python 3.11.x` 或更高版本。若提示找不到命令，请安装 Python，并在安装时勾选添加到 PATH，然后关闭并重新打开 PowerShell。

部分电脑使用 Windows Python Launcher，可以用下面的命令检查：

```powershell
py --version
```

若只有 `py` 可用，第 3 节创建环境时可以执行 `py -m venv .venv`。后续统一使用虚拟环境内的 Python 路径即可。

### 2.3 检查 Node.js 和 npm

```powershell
node --version
npm.cmd --version
```

建议使用 Node.js 22.12 或以上的 LTS 版本。本项目曾使用 Node.js `22.23.2`、npm `10.9.8` 完成前端安装和构建。

若没有安装，请从 Node.js 官方网站 `https://nodejs.org/` 安装 LTS 版本，再重新打开终端。

本文使用 `npm.cmd`，是为了避免 Windows PowerShell 对 `npm.ps1` 执行策略的限制。它与 `npm` 使用的是同一套包管理工具。

## 3. 安装项目依赖

这一节一般只需要在首次使用、更换电脑或依赖更新时执行。

### 3.1 创建独立的 Python 环境

在项目根目录执行：

```powershell
cd D:\work\cook-code-v2
python -m venv .venv
```

执行后会出现 `.venv` 文件夹。它只用于本项目，避免与电脑上的其他 Python 项目相互影响。

如果已经有可用的 `.venv`，不必重复创建。

### 3.2 安装后端依赖

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
```

最后一个命令末尾的 `.` 不能省略，它表示“安装当前目录里的项目”。成功时通常会看到安装完成的提示，不应有红色异常信息。

本文直接使用 `.venv\Scripts\python.exe`，不要求先“激活环境”，也不需要为此修改 Windows 执行策略。

### 3.3 安装前端依赖并构建网页

```powershell
cd D:\work\cook-code-v2\frontend
npm.cmd ci
npm.cmd run build
```

`npm.cmd ci` 会按照 `package-lock.json` 安装本项目已记录的依赖版本。安装需要网络；已有 `node_modules` 时，该命令会重新安装依赖。

构建成功后，通常看到 `built in ...`，并生成 `frontend/dist` 目录。不要手动编辑这个目录，网页源码在 `frontend/src`。

完成后回到根目录：

```powershell
cd D:\work\cook-code-v2
```

## 4. 配置大模型：API Key 到底填在哪里

### 4.1 先向模型服务商确认三样东西

| 内容 | 说明 |
| --- | --- |
| API Key | 调用服务的密钥，类似密码，不要公开 |
| API 基础地址 `base_url` | 模型接口地址，不是聊天网页的网址 |
| 模型 ID `model` | 接口识别的模型名称，必须与服务商提供的一致 |

用于 Agent 的模型还需要支持 **Tool Calling / Function Calling**，也就是“模型可以选择工具并传递参数”。能聊天的模型，不一定支持这项能力。

模型调用可能产生服务商费用。配置正确也不代表账户一定有余额、模型权限或足够的调用额度。

### 4.2 两个文件各负责什么

| 文件 | 应该填写什么 |
| --- | --- |
| `D:\work\cook-code-v2\config\llm.toml` | 服务名称、模型 ID、API 地址，以及各任务使用哪个服务 |
| `D:\work\cook-code-v2\secrets.toml` | API Key 和其他密码 |

可以用 VS Code 或记事本打开这些文件。保存时使用 UTF-8，文件名不能变成 `secrets.toml.txt`。Windows 文件资源管理器中可打开“查看 → 显示 → 文件扩展名”帮助确认。

如果 `secrets.toml` 不存在，在项目根目录新建它即可。**不要求存在 `secrets.toml.example`。如果文件已经存在，请编辑现有文件，不要直接覆盖掉已填好的密钥和密码。**

### 4.3 第一步：填写 `config/llm.toml`

下面以服务名称 `deepseek`、OpenAI 兼容接口为例。**将下面这一份作为完整结构参考，整理现有文件，不能把它重复追加在旧 `[routing]` 后面。**

```toml
[providers.deepseek]
kind = "openai_compat"
model = "替换为服务商提供的模型ID"
base_url = "https://api.deepseek.com"

[routing]
agent = "deepseek"
standardize = "deepseek"
classify = "deepseek"
refine = "deepseek"
structure = "deepseek"
standard_process = "deepseek"
```

请把 `model` 替换为你实际有权限调用的模型 ID，并确认基础地址适用于你的服务。示例中的中文占位文字不能作为真实模型名调用。

如果你使用其他 OpenAI 兼容服务，同样填写对应的地址和模型 ID。项目会在基础地址后追加 `/chat/completions`，所以不要把完整的 `/chat/completions` 路径填进 `base_url`。服务商要求的 `/v1` 等基础路径则应按其说明保留。

这几个字段分别表示：

| 字段 | 如何理解 |
| --- | --- |
| `[providers.deepseek]` | 定义一组名叫 `deepseek` 的模型服务配置 |
| `kind = "openai_compat"` | 用 OpenAI 兼容协议调用服务；不是厂商名称 |
| `model` | 实际请求的模型 ID |
| `base_url` | API 基础地址 |
| `[routing]` | 指定不同业务任务使用哪组配置 |
| `agent` | 自然语言理解、选择工具、多步编排 |
| `standardize` | 整理原始菜谱 |
| `classify` / `refine` | 分类及细化菜谱步骤 |
| `structure` | 生成结构化菜谱 |
| `standard_process` | 可选的标准工艺模型填充任务 |

同一个文件中，`[routing]` **只能出现一次**。例如，先保留模板里的空 `[routing]`，再追加另一个 `[routing]`，会报 `TOMLDecodeError`。请合并成一节，而不是保留两节。

### 4.4 第二步：填写根目录 `secrets.toml`

如果你的文件里已经有 `[llm]` 和 `provider`，可以继续使用下面的写法：

```toml
[llm]
provider = "deepseek"
api_key = "替换为你的真实API_KEY"
base_url = ""
model = ""

[graph]
password = ""
```

这里的 `provider` **填写服务配置名称，不填写 API Key、模型名或网址**。它必须与 `config/llm.toml` 里的名称对应：

```text
config/llm.toml： [providers.deepseek]
config/llm.toml： agent = "deepseek"
secrets.toml：    provider = "deepseek"
```

如果你使用 `[providers.openai]`，这几个地方就统一写 `openai`。名称可以自定义，但拼写必须一致。

`secrets.toml` 中的 `base_url`、`model` 可以留空，因为前一步已经在 `config/llm.toml` 中填写；当两边都有值时，程序优先使用 `config/llm.toml` 中的模型和地址。

`[graph]` 是 Neo4j 密码的位置。暂时不用 Neo4j 时，密码留空，并按第 5.1 节将图谱 URI 留空。

### 4.5 另一种密钥写法：按服务名称保存

如果以后要使用多个模型服务，也可以使用下面的结构：

```toml
[llm.providers.deepseek]
api_key = "替换为你的真实API_KEY"

[graph]
password = ""
```

这时无需额外填写 `provider`，名称已经在 `[llm.providers.deepseek]` 中说明。它与上一节的平铺写法都受支持，初次配置选一种即可。若两种写法同时存在，同名服务的嵌套 `api_key` 优先。

不要把配置示例原封不动再追加进已有文件，避免出现重复的 `[llm]` 或 `[graph]`。

### 4.6 如果使用 Anthropic 接口

服务配置中的 `kind` 使用 `anthropic`，填写对应模型和基础地址。项目会在地址后追加 `/v1/messages`，因此基础地址不要重复包含这段路径。

例如可以使用 `[providers.claude]` 和 `[routing]` 中的 `agent = "claude"`，密钥则对应 `provider = "claude"` 或 `[llm.providers.claude]`。不要仅修改 `kind` 而遗漏名称、模型和密钥的对应关系。

### 4.7 暂时不配置大模型可以吗

可以。若要明确保持未配置状态，`config/llm.toml` 可以使用空配置：

```toml
[providers]

[routing]
```

Agent 会显示 `demo_rules`。你可以查询已有菜谱、查看已保存工艺，并对已有有效资产使用设备适配器；不能把规则演示当成真正的自然语言智能推理，也不能依靠它编译一份新的自然语言菜谱。

## 5. 配置 Neo4j：可选

Neo4j 不是启动项目的前提。第一次运行，建议先用本地离线图谱，确认其他功能正常后再接入。

### 5.1 不使用 Neo4j 时

编辑 `config/graph.toml`：

```toml
[graph]
uri = ""
username = ""
database = "neo4j"
```

URI 为空表示不配置 Neo4j 同步。系统仍可在本地资产库中保存、查询图谱。

### 5.2 使用 Neo4j 时

先准备好运行中的 Neo4j 服务，以及对应的用户名、密码和数据库名。仅填写配置文件不会自动安装或启动 Neo4j。

在项目根目录安装驱动：

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[graph]"
```

在 `config/graph.toml` 填写地址、用户名和数据库名：

```toml
[graph]
uri = "neo4j://127.0.0.1:7687"
username = "neo4j"
database = "neo4j"
```

在**根目录的同一份 `secrets.toml`** 中填写密码：

```toml
[graph]
password = "替换为你的Neo4j密码"
```

如果文件中已经有 `[graph]`，只修改其中的 `password`，不要再添加第二个 `[graph]`。用户名实际从 `config/graph.toml` 读取，密码实际从 `secrets.toml` 读取。

`7687` 通常是数据库驱动连接端口；Neo4j Browser 常用的 `7474` 是网页端口，不应混淆。如果使用 Aura 等云服务，使用服务提供的 `neo4j+s://...` 地址。

网页能显示“已配置”，只说明有 URI，并不代表数据库已经连通。工作台图谱不会因为填写了 URI 就自动同步到 Neo4j；需要同步时，使用第 13.3 节的命令。

## 6. 检查配置文件是否写对

在项目根目录执行下面的命令，只检查 TOML 语法，**不会输出密钥内容，也不会连接外部模型或数据库**：

```powershell
.\.venv\Scripts\python.exe -c "import tomllib; from pathlib import Path; paths=[Path('config/llm.toml'),Path('config/graph.toml')]; paths += [Path('secrets.toml')] if Path('secrets.toml').exists() else []; [tomllib.loads(p.read_text(encoding='utf-8')) for p in paths]; print('TOML syntax OK')"
```

看到 `TOML syntax OK` 表示这些文件的语法可以解析，**不表示 API Key 正确、模型存在或数据库密码正确**。

如果报错，优先检查：同名配置节是否重复；引号是否使用英文半角双引号 `"`；是否漏了右引号；是否把 TOML 内容误放到了 JSON 文件里。

项目当前不会自动加载 `.env`。不要以为把 API Key 写进 `.env` 就会生效。本文推荐统一把密钥写入根目录的 `secrets.toml`。

如需将密钥文件放在别处，可以在**启动后端的同一个终端**中指定：

```powershell
$env:COOKING_SECRETS_FILE = "D:\private\cooking-secrets.toml"
```

设置后再启动后端。新开终端不会自动继承你在旧终端中临时设置的这个值。

## 7. 启动系统并打开网页

有两种启动方式。初次使用建议选择 **方式 A：只启动一个后端窗口**。两种方式不需要同时使用。

### 7.1 方式 A：构建后，由后端提供网页

前提：已经完成第 3 节，`frontend/dist/index.html` 已生成。

打开 PowerShell，执行：

```powershell
cd D:\work\cook-code-v2
.\.venv\Scripts\python.exe -m apps.api.main
```

看到下面的信息就表示后端已经启动：

```text
Uvicorn running on http://127.0.0.1:8003
```

终端停在那里等待，是正常情况。**不要关闭这个窗口**，然后打开浏览器访问：

```text
http://127.0.0.1:8003/
```

本方式每天只需要启动这一个程序。不修改前端源码时，无须每次运行 `npm ci` 或重新构建。

### 7.2 方式 B：前后端分别启动

适合需要修改网页源码、实时查看变化的时候。

终端一启动后端：

```powershell
cd D:\work\cook-code-v2
.\.venv\Scripts\python.exe -m apps.api.main
```

另外打开终端二，启动前端：

```powershell
cd D:\work\cook-code-v2\frontend
npm.cmd run dev -- --host 127.0.0.1
```

保持两个终端都打开，浏览器访问 `http://127.0.0.1:5173/`。Vite 会把 `/api` 请求转发到后端 `8003`。

如果 Vite 提示端口占用并选择了其他端口，请看终端实际显示的访问地址；后端代理目标仍是 `8003`。

### 7.3 确认服务真的启动了

在浏览器打开：

```text
http://127.0.0.1:8003/api/health
http://127.0.0.1:8003/api/agent/health
```

看到 JSON 文字是正常现象，这是后端状态，不是网页故障。

| 字段或值 | 表示什么 |
| --- | --- |
| `status: "ok"` | 后端能响应状态查询 |
| `version: "2.9.0"` | 当前 API 应用版本 |
| Agent 的 `mode: "demo_rules"` | 模型配置未满足要求，使用规则演示 |
| Agent 的 `mode: "llm"` | 检测到 Agent 路由、模型、地址和密钥配置 |
| `llm_configured: true` | 配置存在，仍需实际发起对话验证连通性 |
| `neo4j_sync: "offline"` | 未设置 Neo4j URI，使用离线图谱 |

`REAL`、`llm` 或 `configured` 等标记不是远程连通性测试。实际发送需求成功、并看到真实工具结果，才能证明对应链路可用。

## 8. 第一次使用：一步一步操作

### 8.1 认识网页各区域

首页沿用旧版的“用户功能／管理功能”双入口。进入工作区后，使用左侧导航切换功能，右侧显示业务操作和结果；点击“返回首页”可以回到双入口。

| 区域 | 怎么使用 |
| --- | --- |
| 首页 | 选择工作区，查看本机资源和服务状态 |
| 用户功能 → 烹饪大师复刻 | 预览两个样本视频或本地视频，生成精细化菜谱后自动保存快照并继续生成图谱，视频仅供预览 |
| 用户功能 → 菜谱录入 | 用中文表单填写名称、食材和做法，再开始整理菜谱 |
| 用户功能 → 智能问答 | 输入自然语言需求，查看中文工具进度和真实结果 |
| 用户功能 → 流程查询 | 选择、新建或批量导入菜谱，查看分层图并下载 SVG 和 JSON |
| 用户功能 → 工艺查询 | 选择菜谱和设备，按需生成标准工艺，查看并下载设备工艺文件 |
| 用户功能 → 执行中心 | 创建本地任务、关联文件、确认人工核对、等待设备接入或取消。没有真实设备派发 |
| 管理功能 → 菜谱库 | 搜索、刷新、选择已保存菜谱，查看食材与步骤 |
| 管理功能 → 工艺文件库 | 查看标准工艺、下载工艺文件、查询资产版本 |
| 管理功能 → 设备库 | 查看BTBU机械臂、美的微蒸烤一体机、家庭明火炒菜机适配能力 |
| 管理功能 → 系统配置 | 查看模型模式、图谱配置和本地存储说明 |

工艺和流程页面顶部提供“当前菜谱”选择框；没有选择时会提示先选择菜谱。当前图谱页面展示实体列表和统计信息，不是可拖动的图形编辑器。系统配置页面也不是在线修改密钥的表单。页面使用中文名称和中文状态，下载文件仍保留业务接口所需的数据格式。

### 8.2 先查询已有菜谱

从首页进入用户功能，再选择左侧“智能问答”，输入：

```text
查询已有菜谱
```

点击“发送”，查看工具调用进度和最终返回的中文菜谱列表。

界面使用菜谱名称展示已有资产。点击菜谱结果可前往资源库；也可以在问答右侧的“当前菜谱”中选择目标，后续需求会自动附带当前菜谱信息，无需手动填写内部编号。

如果列表为空，说明当前这份资产库里还没有菜谱。仓库里的测试数据不会自动变成你的运行时菜谱库；请按下一节新建菜谱。

### 8.3 新建并编译一份菜谱

本操作需要可用的大模型配置。进入“用户功能 → 菜谱录入”，分别填写菜谱名称、食材与用量、烹饪步骤。食材和步骤每行填写一项，然后点击“开始整理菜谱”。任务进度会显示在右侧，成功后可以进入菜谱库查看。

如果已有菜谱文件，也可以点击“导入菜谱文件”。文件使用下面的数据格式，导入后会自动填入中文表单：

```json
{
  "name": "番茄炒蛋",
  "ingredients": [
    "番茄 200克",
    "鸡蛋 2个",
    "食用油 15毫升",
    "盐 2克"
  ],
  "steps": [
    "番茄洗净切块，鸡蛋打散。",
    "锅中加入食用油，中火加热，倒入蛋液炒至凝固后盛出。",
    "锅中放入番茄翻炒2分钟，再倒入鸡蛋，加入盐翻炒30秒后装盘。"
  ]
}
```

导入并确认表单内容后，点击“开始整理菜谱”，等待任务结束，再刷新菜谱库。

输入应是一个完整 JSON 对象，使用双引号，不要在最后一个元素后加逗号，也不要把 Markdown 的三个反引号复制进去。这个示例演示输入格式，不保证模型输出必然通过所有校验或适配所有设备。

若返回 `pending_review`，说明需要人工审核。Agent 不会自动批准审核；当前工作台也没有完整的人工审核编辑/批准页面，不要为了继续流程而直接修改数据库状态。

### 8.4 让真实 Agent 完成多步任务

确认智能问答显示“模型模式”，并且菜谱库中确实有目标菜谱，再输入：

```text
查找已有的冬笋炒肉丝，优先复用有效菜谱和标准工艺，查询BTBU机械臂能力，然后生成或复用执行工艺，告诉我哪些地方需要人工确认。
```

把菜名换成你的实际菜谱名称。如果名称相近或模型找不到目标，可以在右侧“当前菜谱”中选中菜谱，再输入：

```text
为当前菜谱查询标准工艺和设备能力，再生成BTBU机械臂执行工艺。优先复用已有资产，不派发设备指令。
```

预期能看到查询菜谱、取得标准工艺、查询设备、生成执行工艺等必要工具步骤，以及真实返回结果。Agent 会根据结果选择下一步，并非每次都必须执行所有工具。

一次 Agent 请求最多执行 10 次工具调用。当前接口没有独立的长期会话 ID；不要依赖上一条消息记住的菜谱编号，复杂需求最好在同一条消息中写完整。

### 8.5 没有模型时怎么演示

在“规则演示”模式下，先在右侧“当前菜谱”中选择一份实际存在的菜谱，再分开输入以下内容：

```text
查询已有菜谱
查询设备
查询标准工艺
生成BTBU机械臂执行工艺
查询图谱
查询资产版本
```

这是一套有限的规则匹配，不会像真实模型一样理解任意表达或自主完成多步推理。遇到不匹配的表达，请按上述格式输入，或切换为已配置的真实模型。

### 8.6 手动查看菜谱和生成设备工艺

1. 在“管理功能 → 菜谱库”点击一份菜谱，查看食材和做法。
2. 点击“查看标准工艺”，或在用户工作区进入“工艺查询”。
3. 选择设备，点击“生成工艺文件”。BTBU机械臂可下载调用文本，美的微蒸烤一体机可下载工作流 JSON。历史菜谱缺少有效标准工艺时，先在复刻页完成精细化与图谱生成。
4. 点击“下一步：进入执行中心”，核对菜谱、设备和标准工艺版本。
5. 点击“创建执行任务”，再加载已有工艺文件或生成工艺文件。切换执行文件后需重新检查警告。
6. 有警告时阅读并确认人工核对，随后可登记“等待设备接入”，也可以取消任务。任务记录保存在本地数据库，等待状态不触发设备操作。

页面中的步骤展示为中文，下载文件保留可供业务服务读取的结构化数据。生成文件不代表已向设备发送任何指令。

## 9. 看懂结果和状态

| 状态/字段 | 含义 | 你接下来怎么做 |
| --- | --- | --- |
| `HIT` | 找到了匹配的有效资产，直接复用 | 查看已有结果，不必重复生成 |
| `MISS` | 没有命中；根据操作可能表示缺失或本次新生成 | 同时看 `reason`、`message` 和返回资产，不能单看一个词 |
| `STALE` | 衍生结果与当前输入/生成配置不匹配 | 请求取得/重建标准工艺，再生成设备工艺 |
| `pending_review` | 菜谱校验需要人工审核 | 停止自动生成，人工检查输入和审核记录 |
| `needs_recipe_id` | 工具不知道要操作哪份菜谱 | 复制库里的实际 `recipe_id` |
| `needs_input` | 新菜谱信息不完整 | 补充菜名、食材和步骤 |
| `requires_review: true` | 存在警告、人工操作或不支持项 | 查看 `warnings`、`unsupported`、工艺步骤 |
| `dispatched: false` | 没有向真实设备发指令 | 这是当前系统的正常边界 |
| `status: "complete"` | 本次编排或后台任务已结束 | 仍要看工具结果；结束不等于所有业务都成功 |
| `error` / `failed` | 配置、模型、参数或业务执行出错 | 查看具体错误，不要当作成功结果使用 |

美的微蒸烤一体机 工艺可能包含 `HUMAN` / `OPERATOR_CONFIRM`，表示需要人工完成或确认。BTBU机械臂 可能包含不支持的物料或默认参数警告。**生成一份工艺资产，不代表该工艺已经完整可执行，更不代表设备已经做完菜。**

## 10. 以后每天怎么启动、停止和重启

### 10.1 日常启动：不修改网页时

首次构建成功后，每次只需要：

```powershell
cd D:\work\cook-code-v2
.\.venv\Scripts\python.exe -m apps.api.main
```

打开 `http://127.0.0.1:8003/`。不要每天重建虚拟环境，也不要每天重新安装依赖。

### 10.2 怎么停止

切换到运行服务的终端，按 `Ctrl+C`，等待退出。使用前后端分开启动方式时，分别停止两个终端中的服务。

任务运行过程中关闭终端，会中断服务。建议先等待当前任务结束再退出。

### 10.3 改完模型或 Neo4j 配置后怎么办

保存文件，停止后端，再按启动命令重新运行。后端默认没有开启自动重载，单纯刷新网页不能保证已缓存的模型配置更新。

### 10.4 修改网页源码后怎么办

使用开发服务器时，Vite 通常会自动刷新。使用 `8003` 的构建页面时，执行：

```powershell
cd D:\work\cook-code-v2\frontend
npm.cmd run build
```

然后刷新浏览器，必要时按 `Ctrl+F5` 强制刷新。没有更新依赖时不需要重新执行 `npm ci`。

## 11. 数据保存、备份和迁移

| 路径 | 保存什么 |
| --- | --- |
| `var/graph-demo/registry.sqlite3` | 工作台的 SQLite 资产索引、版本和关系 |
| `var/graph-demo/assets/` | 菜谱、标准工艺、执行工艺和图谱 JSON |
| `secrets.toml` | 本机模型密钥、Neo4j 密码 |
| `config/` | 应用、模型路由、设备和图谱配置 |
| `frontend/dist/` | 构建出来的网页，可重新生成 |
| `frontend/node_modules/` | 前端依赖，可重新安装 |
| `.venv/` | 本地 Python 环境，可重新创建 |

备份菜谱数据时，先停止后端，再一起备份 `var/graph-demo/`，不要只复制数据库而遗漏 `assets/`。迁移到新电脑时，再按本文重新安装 Python/前端依赖。

密钥文件应单独妥善保存。它被 Git 忽略，不会随普通源码提交自动备份，也不要把它贴到聊天、截图或公开仓库里。

后台任务状态和 SSE 事件存在内存中，后端重启后旧 `job_id` 会失效；已经成功保存的资产仍会保留。

## 12. 常见问题与处理方法

### 12.1 `TOMLDecodeError`、`Cannot declare ... twice`

通常是重复声明了 `[routing]`、`[llm]`、`[graph]` 等配置节。按照第 4 节的结构整理，保留每节一次，把字段合并到对应节中，再执行第 6 节的语法检查。

不要把一个“完整配置示例”直接追加到已经存在同名节的文件末尾。

### 12.2 `python`、`node` 或 `npm` 不是内部或外部命令

先确认安装了对应环境，再重新打开终端检查版本。Python 如果只有 `py` 可用，用 `py -m venv .venv` 创建环境；以后执行 `.venv` 内的 Python。

### 12.3 无法运行 `Activate.ps1` 或 `npm.ps1`

可以直接使用本文的 `.\.venv\Scripts\python.exe` 和 `npm.cmd`。无须为了启动本项目更改系统执行策略。

### 12.4 `No module named apps`、`No module named cooking`

通常是用了错误的 Python 或没有安装当前项目。在根目录重新执行：

```powershell
cd D:\work\cook-code-v2
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m apps.api.main
```

### 12.5 `vite` 不是命令、找不到前端依赖

确认在 `frontend` 目录执行，并先安装依赖：

```powershell
cd D:\work\cook-code-v2\frontend
npm.cmd ci
npm.cmd run build
```

若安装报 DNS、代理、网络超时或下载失败，记录具体错误，检查当前网络和 npm 配置。不要删除锁文件或反复改依赖版本来掩盖网络问题。

### 12.6 浏览器无法打开、连接被拒绝

确认后端终端还在运行并显示 `8003`；使用 `5173` 时还必须有 Vite 终端。再打开 `/api/health` 区分“后端没有启动”和“网页加载出了问题”。

如果 `8003` 根页面显示让你启动前端服务器的 JSON，说明还没有构建网页。执行 `npm.cmd run build`，或改用前后端分开的开发方式。

### 12.7 `8003` 端口被占用、`WinError 10048`

可能已经有一个后端在运行。先访问 `/api/health` 确认；找到你之前启动的终端后按 `Ctrl+C`，再重新启动。不要随意结束不认识的进程。

当前 API 启动入口固定使用 `127.0.0.1:8003`，仅修改 `config/app.toml` 的端口不会自动改变这个入口；Vite 代理目标也固定指向 `8003`。

### 12.8 Agent 一直显示 `demo_rules`

逐项检查：`[routing]` 是否包含 `agent`；它是否对应一个 `[providers.名称]`；模型名和地址是否非空；密钥名称是否匹配；文件是否误存为 `.txt`；是否重启了后端。

如果设置了 `COOKING_SECRETS_FILE`，程序可能正在读取另一份密钥文件。可在启动终端用 `Get-Item Env:COOKING_SECRETS_FILE -ErrorAction SilentlyContinue` 查看指定路径，这不会打印密钥。

### 12.9 模型报 401、403、404、429 或超时

| 错误 | 优先检查 |
| --- | --- |
| 401 / 403 | API Key、账户权限、服务商限制 |
| 404 | API 基础地址、模型 ID、是否错误重复拼接路径 |
| 429 | 模型服务限流、账户额度；若来自本系统任务接口，则可能是后台任务并发上限 |
| 不支持 `tools` / Tool Calling | 当前模型或接口不支持 Agent 原生工具调用 |
| 超时 / 连接失败 | 网络、代理、服务商可用性、当前任务耗时 |

不要把完整的密钥或授权请求头发出来排查。可以提供已隐藏敏感信息的报错类型。

### 12.10 菜谱库为空或返回 `recipe not found`

先确认是否成功编译并保存过菜谱，以及是否换过运行目录、数据库文件或电脑。不要假设示例 `dish_冬笋炒肉丝` 在每台电脑上都存在；应从自己的菜谱库复制实际 ID。

### 12.11 Neo4j 已配置但查询不到数据

检查 Neo4j 服务是否启动、用户名和密码是否正确。配置 URI 本身不会自动同步数据，请对已存在的菜谱执行第 13.3 节的 `project ... --sync`。

暂时不需要连接时，可把 `config/graph.toml` 中的 URI 清空，重启后端后继续使用离线图谱。

### 12.12 工具进度中断或 SSE 连接失败

确认后端仍在运行，查看后台终端错误并查询任务状态。刷新页面可能断开当前页面订阅；不要立刻重复提交多次相同生成任务。后端重启后，之前的内存任务 ID 无法继续查询。

## 13. 进阶：接口、命令行和检查工具

普通网页用户可以跳过这一节。

### 13.1 常用接口

打开 `http://127.0.0.1:8003/docs`，可以查看参数和响应结构。

| 方法与路径 | 用途 |
| --- | --- |
| `GET /api/health` | 服务状态 |
| `GET /api/config/status` | 无密钥内容的配置状态 |
| `GET /api/recipes` | 已有菜谱列表 |
| `GET /api/recipes/{recipe_id}` | 菜谱资产层 |
| `GET /api/recipes/{recipe_id}/process` | 已保存的标准工艺 |
| `POST /api/recipes/{recipe_id}/execution` | 生成/复用设备执行资产 |
| `GET /api/recipes/{recipe_id}/graph` | 菜谱图谱 |
| `GET /api/devices` | 设备适配能力 |
| `GET /api/agent/health` | Agent 模式 |
| `GET /api/agent/tools` | 工具清单 |
| `POST /api/agent/jobs` | 提交自然语言 Agent 任务 |
| `POST /api/jobs` | 提交原始菜谱编译任务 |
| `GET /api/jobs/{job_id}` | 后台任务状态 |
| `GET /api/jobs/{job_id}/events` | SSE 进度和结果 |
| `GET /api/assets/{kind}/{asset_id}` | 保存的资产 JSON，可加 `revision` 查询参数 |

Agent 的七个工具是 `list_recipes`、`compile_recipe`、`get_process`、`list_devices`、`build_execution`、`query_graph` 和 `get_assets`。`get_process` 可以从有效 Canonical 重建标准工艺，`get_assets` 可以查看资产层与版本。

如果用 PowerShell 调用包含中文的接口，建议把 JSON 编码为 UTF-8 字节，避免旧版 PowerShell 的中文编码问题：

```powershell
$body = @{ message = "查询已有菜谱" } | ConvertTo-Json
$bytes = [System.Text.Encoding]::UTF8.GetBytes($body)
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8003/api/agent/chat -ContentType "application/json; charset=utf-8" -Body $bytes
```

### 13.2 从 Compiler 输出文件生成标准工艺

下面的 `dish_graph.json` 必须是 Compiler 的最终图结构文件，不是第 8 节的原始菜谱输入。示例文件名要换成实际路径：

```powershell
.\.venv\Scripts\python.exe -m apps.ops.main process build .\dish_graph.json .\out
```

程序会输出生成文件的路径。取得实际标准工艺文件后，可以校验、预览：

```powershell
.\.venv\Scripts\python.exe -m apps.ops.main process validate .\out\你的实际标准工艺文件.json
.\.venv\Scripts\python.exe -m apps.ops.main process inspect .\out\你的实际标准工艺文件.json
```

`process build` 可追加 `--use-llm` 使用配置好的 `standard_process` 路由。没有这个选项时使用确定性构建。

### 13.3 把工作台菜谱图谱同步到 Neo4j

先完成第 5 节、启动 Neo4j，并从工作台复制实际菜谱 ID。以下 ID 只是示例：

```powershell
.\.venv\Scripts\python.exe -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 project "dish_冬笋炒肉丝" --sync
```

离线查询本地投影：

```powershell
.\.venv\Scripts\python.exe -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 query "dish_冬笋炒肉丝"
.\.venv\Scripts\python.exe -m apps.ops.main graph --registry var/graph-demo/registry.sqlite3 find Ingredient "冬笋"
```

务必保留 `--registry var/graph-demo/registry.sqlite3`。命令行默认数据库是 `var/registry.sqlite3`，与工作台使用的数据库不同，省略后可能查不到工作台已有菜谱。

### 13.4 检查运行中的工作台链路

以下脚本要求：后端和 Vite 都已启动，并且资产库已有菜谱及标准工艺：

```powershell
.\.venv\Scripts\python.exe scripts/check_workbench.py
```

它会查询真实资产、提交 BTBU机械臂 工艺请求、检查重复请求 HIT、SSE、静态资源和 Vite 代理。它会调用当前配置的 Agent，模型已配置时可能产生模型请求和费用；也可能生成并保存执行资产。它不会派发真实设备指令。

### 13.5 开发者测试

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider tests -q
```

普通使用者不需要在每次启动前运行测试。部分测试使用临时数据库，不代表真实远程 LLM 或 Neo4j 已连通。

## 14. 当前能力和验证范围

已经实现的主链路是：原始菜谱 → Compiler 校验 → Canonical 菜谱 → 标准工艺 → BTBU机械臂/美的微蒸烤一体机 执行资产，并通过 AssetStore 保存和复用。Agent 在其外层编排这些业务工具。

V2-9 交付时，前端依赖安装、生产构建、FastAPI、HTTP/SSE、资产读取、执行资产重复命中、离线图谱和定向集成测试已通过。真实模型多步调用需要本机实际配置和运行验证，配置存在性检查不能代替真实请求。

交付时浏览器自动化受环境限制，未完成完整可视化点击验收；Neo4j 实库同步同样需要在配置好的环境验证。这些是已记录的验证边界，不代表所有用户机器上都会遇到相同环境问题。

系统不连接真实烹饪设备，不实现真实设备派发、视频识别或遥测。人工审核不能由 Agent 自动批准，工艺中的不支持项不能当作完整可执行结果。

后台 Agent/编译任务默认共享 2 个并发名额，超出时返回 429。Compiler 的标准化、细化和结构化阶段默认预算为 120 秒；异步整菜谱编译默认在 600 秒后报告超时，不保存迟到结果。阶段预算是协作式检查，不会强制终止已进入的本地函数或线程。相关配置位于 `config/app.toml`。

项目默认面向本地运行。若将来需要给其他电脑或公网用户访问，应另外评估认证、网络、密钥和部署方式，不要直接把开发服务当成公网生产环境。

## V2-12：旧格式图谱 JSON 与服务端分层图

图谱页默认使用服务端旧版五层 SVG：L0 菜品、L1 标签、L2 阶段、L3 抽象步骤、L4 具体步骤。V2 语义关系图保留为可选次要视图，不能作为旧格式 JSON 导出。

| 接口 | 内容 |
| --- | --- |
| `GET /api/recipes/{recipe_id}/graph/layered` | 旧版分层图，返回 `svg/source/source_path`；不合规数据返回 409 与具体校验问题 |
| `GET /api/recipes/{recipe_id}/graph.json` | 下载旧格式 `final_json`；Legacy 返回唯一权威历史文件的原始 JSON 对象 |
| `GET /api/recipes/{recipe_id}/graph` | 原 V2 语义投影，返回契约不变 |
| `POST /api/recipes/{recipe_id}/graph/project` | 原 V2 语义投影生成，行为不变 |

新编译在组装后严格校验图谱 JSON，错误进入人工审核；成功保存时 Recipe payload 增加 `graph_json`。读取旧 revision 只在内存导出，不回填运行资产。没有历史源或缺少可靠字段时不补造节点。

注意：现有 53 份权威历史 JSON 全部满足结构 schema，但只有 1 份满足本轮更严格的阶段描述、状态分类及无环规则；52 份分层渲染会明确返回 409。Legacy 原文下载仍可用。详情及逐菜谱清单见 `docs/audit/V2-12_GRAPH_PARITY_DELIVERY.md`，不能将“53 道全部默认出图”标为已通过。

更新后端代码后，需要在原服务终端重启后端以加载新增路由；本轮没有强制重启已有 8003 服务。隔离 HTTP 验收使用 8012 与复制的临时库，验收后已停止。生产 Registry 和资产目录不做修复或迁移。
