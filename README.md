# CookingSystem

CookingSystem 是一个本地运行的烹饪知识库和菜谱工艺系统，包含两个可以同时启动的应用：

- **Cooking Expert（V2）**：菜谱编译、工艺生成、设备适配和 Agent 工作台。
- **CKBMS**：共享知识库的浏览、编辑、版本和归档管理界面。

两个应用通过 `cook-data-core` 访问同一份 SQLite 注册表和 JSON 资产。默认数据目录是 `cook-code-v2/var/graph-demo`，其中必须存在 `registry.sqlite3`。

## 环境要求

- Windows（当前启动脚本为 `.bat`）
- Python 3.11 或更高版本
- Node.js 22 LTS（包含 npm）
- 可选：LLM API 配置；没有模型配置时仍可启动并浏览已有数据
- 可选：Neo4j；基础启动和本地 SQLite 图谱不依赖 Neo4j

检查版本：

```powershell
python --version
node --version
npm --version
```

## 首次安装

在项目根目录 `D:\work\cookingsystem` 执行：

```powershell
# 安装共享数据层
python -m pip install -e .\cook-data-core

# 安装 Cooking Expert 后端及测试依赖
python -m pip install -e ".\cook-code-v2[test]"

# 安装 CKBMS 后端依赖
python -m pip install -r .\cook-database\backend\requirements.txt

# 安装两个前端的 npm 依赖
cd .\cook-code-v2\frontend
npm install
cd ..\..\cook-database
npm install
cd ..
```

如果只使用其中一个应用，可以只安装对应的前端和后端依赖。

## 一键启动（推荐）

双击项目根目录的 `start-all.bat`，或在 PowerShell 中执行：

```powershell
.\start-all.bat
```

脚本会打开两个终端窗口：

| 服务 | 地址 | 说明 |
| --- | --- | --- |
| Cooking Expert API | `http://127.0.0.1:8003` | V2 FastAPI 后端 |
| Cooking Expert 前端 | `http://127.0.0.1:5173` | V2 React/Vite 工作台 |
| CKBMS API | `http://127.0.0.1:8004` | 知识库管理后端 |
| CKBMS 前端 | `http://127.0.0.1:5174` | 知识库管理界面 |

启动后打开：

- Cooking Expert：<http://127.0.0.1:5173>
- CKBMS：<http://127.0.0.1:5174>
- Cooking Expert API 文档：<http://127.0.0.1:8003/docs>
- CKBMS 健康检查：<http://127.0.0.1:8004/api/health>

停止项目端口上的服务：

```powershell
.\stop-all.bat
```

## 分别启动

需要单独运行某个应用时，可以使用根目录脚本：

```powershell
# 仅启动 Cooking Expert（8003 + 5173）
.\start-expert.bat

# 仅启动 CKBMS（8004 + 5174）
.\start-database.bat
```

也可以手动启动，便于查看单个进程的日志。

### Cooking Expert

终端一：

```powershell
cd .\cook-code-v2
$env:PYTHONPATH = "..\cook-data-core\src;src"
$env:COOKING_DATA_ROOT = "$PWD\var\graph-demo"
python -m apps.api.main
```

终端二：

```powershell
cd .\cook-code-v2\frontend
npm run dev -- --port 5173
```

### CKBMS

终端一：

```powershell
cd .\cook-database
$env:PYTHONPATH = "..\cook-data-core\src;."
$env:COOKING_DATA_ROOT = "..\cook-code-v2\var\graph-demo"
python -m backend.main
```

终端二：

```powershell
cd .\cook-database
npm run dev -- --port 5174
```

两个应用必须使用同一个 `COOKING_DATA_ROOT`，否则看到的菜谱和资产会不一致。也可以在启动前把它设置为其他数据目录，但该目录必须包含 `registry.sqlite3` 和 `assets`：

```powershell
$env:COOKING_DATA_ROOT = "D:\\data\\cooking\\graph-demo"
```

## 常用开发命令

Cooking Expert 测试：

```powershell
cd .\cook-code-v2
python -m pytest -p no:cacheprovider tests -q
```

CKBMS 前端检查和构建：

```powershell
cd .\cook-database
npm test
npm run build
npm run check:backend
```

## 目录说明

```text
cook-code-v2/       Cooking Expert V2 后端、前端、配置和运行数据
cook-database/      CKBMS React/Vite 前端及独立 FastAPI 管理后端
cook-data-core/     两个应用共用的 SQLite/资产仓储和数据契约
scripts/            项目级辅助脚本
docs/               架构、接口、迁移和验收文档
start-all.bat       同时启动两个应用
start-expert.bat    启动 Cooking Expert
start-database.bat  启动 CKBMS
stop-all.bat        停止 5173/5174/8003/8004 端口进程
```

## 常见问题

### 提示 `Shared registry not found`

启动脚本找不到共享数据库。确认文件存在：

```powershell
Test-Path .\cook-code-v2\var\graph-demo\registry.sqlite3
```

如果使用自定义数据目录，先设置 `COOKING_DATA_ROOT`，再重新启动。

### 端口已被占用

关闭占用端口的旧进程，或执行：

```powershell
.\stop-all.bat
```

然后再次运行启动脚本。默认端口为 8003、8004、5173 和 5174。

### 页面能打开但接口报错

先检查对应后端：

```powershell
Invoke-RestMethod http://127.0.0.1:8003/api/health
Invoke-RestMethod http://127.0.0.1:8004/api/health
```

再确认前后端使用了相同的 `COOKING_DATA_ROOT`，并查看后端终端中的异常信息。

### PowerShell 无法执行 `npm`

Windows 执行策略限制时可以使用 `npm.cmd` 替代 `npm`，例如 `npm.cmd install` 和 `npm.cmd run dev`。

## 进一步阅读

- `cook-code-v2/README.md`：Cooking Expert 的完整配置、模型、Neo4j、CLI 和部署说明
- `cook-database/README.md`：CKBMS 页面、接口和测试说明
- `docs/ARCHITECTURE.md`：整体架构说明
- `docs/API.md`：项目 API 说明
