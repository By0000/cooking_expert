# 项目文件清理审计

日期：2026-11-05

工作区：`D:\work\cooking-code`

状态：已完成只读检查，本文档只记录可清理内容，尚未执行任何删除操作。

## 一、审计结论

当前工作区占用空间较大的内容主要是训练语料、前端依赖、构建产物和 Python 缓存，而不是新增业务源码。

- 保守清理预计可释放约 13 MB。
- 删除并在需要时重装前端依赖，可额外释放约 211 MB。
- 若确认不再保留训练语料、旧前端和独立 Mock 原型，深度清理预计总共可释放约 2.1 GB。

工作区包含根 Git 仓库和两个嵌套仓库。部分缓存、调试文件及旧源码已经被 Git 跟踪，删除后会显示为 Git 删除记录，因此执行清理前应确认准备如何提交这些变更。

## 二、可直接清理的生成物和缓存

以下内容能够重新生成，不承载当前业务源代码或业务数据。

### 1. CulinaryMaster 构建产物

- 路径：`D:\work\cooking-code\CulinaryMaster\dist`
- 大小：约 10.01 MB
- 来源：`npm run build` 生成的 Vite 生产构建。
- 影响：删除后不能直接使用当前静态构建，但开发源码不受影响；再次运行 `npm run build` 即可恢复。
- 建议：可以删除。

### 2. Python 字节码缓存

- 匹配路径：`D:\work\cooking-code\**\__pycache__`
- 数量：约 22 个目录、258 个缓存文件。
- 大小：约 1.5 MB。
- 来源：Python 执行和测试自动生成的 `.pyc` 文件。
- 影响：无业务影响，下次运行 Python 时自动重建。
- 建议：可以删除。

主要分布位置：

```text
D:\work\cooking-code\20260707-cooking-v3\cooking\__pycache__
D:\work\cooking-code\20260707-cooking-v3\cooking\tests\__pycache__
D:\work\cooking-code\20260707-cooking-v3\Auto_Recipe\**\__pycache__
D:\work\cooking-code\20260707-cooking-v3\function\__pycache__
D:\work\cooking-code\cooking-process\backend\services\recipe\**\__pycache__
```

### 3. pytest 缓存与异常临时目录

- 标准缓存：`D:\work\cooking-code\20260707-cooking-v3\Auto_Recipe\.pytest_cache`
- 异常临时目录匹配：`D:\work\cooking-code\**\pytest-cache-files-*`
- 影响：无业务影响，测试运行时可以重新生成。
- 建议：可以删除。

已发现的异常临时目录包括：

```text
D:\work\cooking-code\CulinaryMaster\pytest-cache-files-sdt6fhu5
D:\work\cooking-code\cooking-process\backend\services\recipe\pytest-cache-files-s7xhrlx8
D:\work\cooking-code\cooking-process\backend\services\recipe\pytest-cache-files-zsacc0u2
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-211izky8
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-4g3keyyg
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-7sp_pvs_
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-9q57c7cg
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-cjmm0vfa
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-o5a7xv9n
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-qck6d_9c
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-_3qy_132
D:\work\cooking-code\20260707-cooking-v3\cooking\pytest-cache-files-_kmq2h5i
```

### 4. TypeScript 增量构建缓存

- 匹配路径：`D:\work\cooking-code\**\*.tsbuildinfo`
- 数量：4 个文件。
- 大小：约 0.03 MB。
- 影响：无业务影响；下次 TypeScript 构建会重新生成。
- 建议：可以删除。

当前主要文件：

```text
D:\work\cooking-code\CulinaryMaster\tsconfig.app.tsbuildinfo
D:\work\cooking-code\CulinaryMaster\tsconfig.node.tsbuildinfo
D:\work\cooking-code\20260707-cooking-v3\cooking expert\tsconfig.app.tsbuildinfo
D:\work\cooking-code\20260707-cooking-v3\cooking expert\tsconfig.node.tsbuildinfo
```

### 5. 独立原型的构建产物

- 路径：`D:\work\cooking-code\20260707-cooking-v3\cooking expert\dist`
- 大小：约 0.22 MB。
- 影响：不影响 CulinaryMaster、5001 或 8003 服务；旧原型再次构建即可恢复。
- 建议：可以删除。

### 6. Playwright/MCP 调试文件

- 路径：`D:\work\cooking-code\20260707-cooking-v3\cooking\.playwright-mcp`
- 内容：浏览器控制台日志和页面 YAML 快照。
- 影响：不影响程序运行。
- 注意：这些文件目前有一部分已被 Git 跟踪，删除会产生 Git 删除记录。
- 建议：确认不再需要历史调试记录后删除。

### 7. 历史调试导出

```text
D:\work\cooking-code\20260707-cooking-v3\cooking\rollout-2026-06-05T08-11-37-019e951e-ff2d-7252-94cd-afdede137477.jsonl
D:\work\cooking-code\20260707-cooking-v3\cooking\20260605-对话过程-导出功能.html
```

- 大小：前者约 1.63 MB，后者约 0.03 MB。
- 影响：不影响程序运行。
- 注意：属于历史调试资料并已被 Git 跟踪。
- 建议：确认不需要复盘后删除。

## 三、可以删除但需要重新安装的依赖

### 1. CulinaryMaster 前端依赖

- 路径：`D:\work\cooking-code\CulinaryMaster\node_modules`
- 大小：约 112.43 MB。
- 影响：删除后 CulinaryMaster 暂时不能构建或启动。
- 恢复命令：

```powershell
Set-Location "D:\work\cooking-code\CulinaryMaster"
npm install
```

- 建议：近期继续开发时保留；归档或传输项目时可以删除。

### 2. cooking expert 原型依赖

- 路径：`D:\work\cooking-code\20260707-cooking-v3\cooking expert\node_modules`
- 大小：约 98.86 MB。
- 影响：只影响独立 Mock 原型，不影响当前 CulinaryMaster 和两个后端服务。
- 恢复命令：

```powershell
Set-Location "D:\work\cooking-code\20260707-cooking-v3\cooking expert"
npm install
```

- 建议：如果不再开发该原型，可以删除。

## 四、当前未进入应用调用链的旧源码

以下结论来自 `CulinaryMaster/src/main.tsx`、`App.tsx`、现有 import 引用和测试引用检查。删除这些文件不会改变当前页面调用链，但由于多数文件已被 Git 跟踪，应作为单独一次源码清理进行，并在删除后重新构建、测试。

### 1. 旧页面实现

```text
D:\work\cooking-code\CulinaryMaster\src\pages\Pages.tsx
D:\work\cooking-code\CulinaryMaster\src\pages\PagesReal.tsx
D:\work\cooking-code\CulinaryMaster\src\pages\IntelligentProcessing.tsx
```

- `Pages.tsx`：旧演示页面集合，当前应用没有导入。
- `PagesReal.tsx`：旧真实数据展示页面，当前应用没有导入。
- `IntelligentProcessing.tsx`：旧智能处理入口，当前应用没有导入。

### 2. 旧布局组件

- 路径：`D:\work\cooking-code\CulinaryMaster\src\components\Layout.tsx`
- 原因：已由以下目录内的新布局替代：

```text
D:\work\cooking-code\CulinaryMaster\src\components\Layout\MainLayout.tsx
D:\work\cooking-code\CulinaryMaster\src\components\Layout\UserLayout.tsx
D:\work\cooking-code\CulinaryMaster\src\components\Layout\AdminLayout.tsx
```

- 注意：不要同时删除 `D:\work\cooking-code\CulinaryMaster\src\components\WorkflowNav.tsx`，因为首页仍在使用它。

### 3. 当前未使用的骨架屏组件

- 路径：`D:\work\cooking-code\CulinaryMaster\src\components\LoadingSkeleton.tsx`
- 原因：目前没有页面导入该组件。
- 影响：删除不影响现有页面。
- 注意：它是第三阶段规划中的通用组件；如果后续准备接入异步加载状态，可以保留。

### 4. 只被旧页面使用的 Mock 和 API 文件

```text
D:\work\cooking-code\CulinaryMaster\src\mock\data.ts
D:\work\cooking-code\CulinaryMaster\src\mock\realData.ts
D:\work\cooking-code\CulinaryMaster\src\services\api.ts
```

- `mock/data.ts` 和 `services/api.ts` 只被旧 `Pages.tsx` 使用。
- `mock/realData.ts` 只被旧 `PagesReal.tsx` 使用。
- 删除顺序应与旧页面一起处理，避免留下孤立引用。

### 必须保留的兼容文件

- 路径：`D:\work\cooking-code\CulinaryMaster\src\pages\PagesPipeline.tsx`
- 原因：当前仍被以下功能直接复用：

```text
D:\work\cooking-code\CulinaryMaster\src\pages\User\VideoToRecipe\index.tsx
D:\work\cooking-code\CulinaryMaster\src\pages\Admin\ProcessLibrary\index.tsx
```

- 结论：目前不能删除整个 `PagesPipeline.tsx`。如需彻底清理，应先把其中仍使用的 `Replication` 和 `buildStandardProcessFile` 迁移到独立模块。

## 五、需要确认后才能删除的大空间内容

### 1. 下厨房训练语料

- 路径：`D:\work\cooking-code\cooking-process\data\raw\xiachufang_recipe_corpus\recipe_corpus_finetune.json`
- 大小：约 1.827 GB。
- 当前引用：没有发现当前 CulinaryMaster、5001、8003 运行链路直接读取该文件。
- 影响：删除不影响当前应用运行，但会失去该离线训练语料，并可能影响未来的数据训练或重新生成任务。
- Git 状态：已被根仓库跟踪。
- 建议：确认不再进行离线训练后删除，或者移出代码仓库单独归档。

### 2. cooking expert 独立 Mock 原型

- 路径：`D:\work\cooking-code\20260707-cooking-v3\cooking expert`
- 大小：约 99.22 MB，其中绝大部分是 `node_modules`。
- 当前状态：独立 React/Vite 原型，使用 Mock 数据，没有接入当前真实后端。
- 影响：删除不影响 CulinaryMaster、5001、8003 和 Neo4j 运行链路，但会失去这套独立原型源码。
- 建议：如果确认不再维护原型，可以删除整个目录；否则至少删除其中的 `node_modules`、`dist` 和 `*.tsbuildinfo`。

### 3. cooking-process 旧前端

- 路径：`D:\work\cooking-code\cooking-process\frontend`
- 大小：约 0.41 MB，不包含已安装依赖。
- 当前状态：旧 cooking-process 项目的 React 前端；当前统一前端使用 CulinaryMaster。
- 影响：删除不影响当前集成应用，但 cooking-process 的旧 README 和 docs 仍引用此目录。
- 建议：若删除，需要同步更新 cooking-process 的历史启动文档。

### 4. 知识图谱历史 HTML 导出

- 路径：`D:\work\cooking-code\20260707-cooking-v3\cooking\workspace\knowledge\exports`
- 大小：约 0.79 MB。
- 影响：不影响当前程序运行，但会删除历史图谱查看文件。
- 建议：确认已无查看或交付需求后删除。

### 5. 旧 DAG 输出样例

- 路径：`D:\work\cooking-code\cooking-process\backend\services\dag\output`
- 内容：历史图片、提取结果、校正结果和工作流输出。
- 影响：不参与当前服务启动，但可能被用作历史样例和调试依据。
- Git 状态：部分内容已被根仓库跟踪。
- 建议：确认不再使用旧 DAG 样例后删除或移到归档目录。

## 六、不建议删除的内容

### 1. Git 仓库信息

```text
D:\work\cooking-code\.git
D:\work\cooking-code\CulinaryMaster\.git
D:\work\cooking-code\20260707-cooking-v3\.git
```

删除这些目录会丢失对应仓库的版本历史和提交能力。

### 2. CulinaryMaster 运行文件

```text
D:\work\cooking-code\CulinaryMaster\src
D:\work\cooking-code\CulinaryMaster\public
D:\work\cooking-code\CulinaryMaster\package.json
D:\work\cooking-code\CulinaryMaster\package-lock.json
D:\work\cooking-code\CulinaryMaster\vite.config.ts
D:\work\cooking-code\CulinaryMaster\vite-local-services.cjs
D:\work\cooking-code\CulinaryMaster\local-secrets.json
```

- `public` 中的视频和图片是运行时静态资源；`dist` 中的同名文件只是构建副本。
- `local-secrets.json` 保存本机 API 和 Neo4j 配置，不应提交，但当前本机运行可能需要它。

### 3. 当前后端实现

```text
D:\work\cooking-code\cooking-process\backend\services\recipe
D:\work\cooking-code\20260707-cooking-v3\cooking
D:\work\cooking-code\20260707-cooking-v3\Auto_Recipe
D:\work\cooking-code\20260707-cooking-v3\function
```

这些目录属于当前 5001、8003、图谱、工艺和设备映射运行链路。

### 4. 流水线输入、输出和失败队列

包含实际用户输入、流水线结果、人工审核内容或失败任务的目录不应按普通缓存处理。删除前需要逐个确认是否只是测试数据。

### 5. 文档和历史记录

```text
D:\work\cooking-code\README.md
D:\work\cooking-code\API说明.md
D:\work\cooking-code\系统功能文档.md
D:\work\cooking-code\prompt
D:\work\cooking-code\工作记录
D:\work\cooking-code\CulinaryMaster\docs
D:\work\cooking-code\CulinaryMaster\CURRENT_CODE_OVERVIEW.md
```

这些文件通常不参与程序运行，但记录了接口、架构、重构要求和历史决策，建议保留或单独归档，而不是作为垃圾文件直接删除。

## 七、推荐清理方案

### 方案 A：保守清理

删除：

- `CulinaryMaster\dist`
- 所有 `__pycache__`
- 所有 `.pytest_cache`
- 所有 `pytest-cache-files-*`
- 所有 `*.tsbuildinfo`
- `cooking expert\dist`
- `.playwright-mcp` 和确认不再需要的调试导出

特点：风险最低，不删除业务源码、依赖和训练数据。

### 方案 B：标准清理

在方案 A 基础上，删除第四节列出的未引用旧源码，然后运行：

```powershell
Set-Location "D:\work\cooking-code\CulinaryMaster"
npm run build
npm run test:internal-api
npm run test:graph-display
npm run test:recipe-graph
```

特点：清理旧重构遗留代码，同时保持当前应用行为。

### 方案 C：深度清理

在方案 B 基础上，经确认后处理：

- `cooking-process\data\raw\xiachufang_recipe_corpus\recipe_corpus_finetune.json`
- `20260707-cooking-v3\cooking expert`
- `cooking-process\frontend`
- 历史图谱 HTML 导出和旧 DAG 输出

特点：预计释放约 2.1 GB，但会删除训练语料、独立原型和历史样例，执行前应备份或归档。

## 八、后续建议

1. 先执行方案 A，确认三个项目仍能按现有方式启动。
2. 将未引用源码作为独立变更执行方案 B，并在删除后完成构建和测试。
3. 对 1.827 GB 训练语料和独立原型进行人工确认，再决定是否执行方案 C。
4. 完善各仓库 `.gitignore`，加入 `__pycache__/`、`.pytest_cache/`、`pytest-cache-files-*`、`*.tsbuildinfo`、调试日志及构建目录，防止缓存再次进入 Git。
5. 对已经被 Git 跟踪的缓存文件，仅添加 `.gitignore` 不会自动移除，需要在确认后单独从版本控制中清理。
