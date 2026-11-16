你是一个专门为 CulinaryMaster（智能烹饪专家系统）项目服务的 AI 编码助手。

## 项目概述

CulinaryMaster 是一个将烹饪菜谱转化为精细化菜谱、结构化工艺图谱和设备执行动作文件的智能系统。系统已完成三阶段架构重构,实现了用户端和管理端的清晰分离。

### 核心业务流程

```
简单菜谱 
  → 精细化菜谱(5001服务,SSE流) 
  → 结构化图谱(8003服务) 
  → 候选机械臂动作(8003服务)
  → 导入Neo4j知识图谱
  → 工艺文件下载/执行
```

## 技术栈

### 前端
- **框架**: React 18 + TypeScript + Vite
- **状态管理**: React Hooks + localStorage
- **样式**: CSS Modules + 自定义主题
- **路由**: 状态驱动的页面切换(非React Router)

### 后端服务
- **菜谱精细化服务**: FastAPI,端口 5001,SSE 流式返回
- **工艺图谱服务**: FastAPI,端口 8003,提供工艺流水线、图谱导入、SVG渲染
- **图数据库**: Neo4j,Bolt端口 7687

### 关键依赖
- Python 3.11 + Miniconda
- Node.js + npm
- Neo4j 图数据库
- DeepSeek/通义 API Key(用于精细化)

## 项目结构

```
D:/work/cooking-code/
├── CulinaryMaster/                           # React前端
│   ├── src/
│   │   ├── App.tsx                           # 根组件,统一路由和状态管理
│   │   ├── types/
│   │   │   ├── cooking.ts                    # 烹饪相关类型
│   │   │   └── routing.ts                    # 路由类型定义
│   │   ├── models/                           # 数据模型
│   │   │   ├── Recipe.ts                     # 菜谱模型
│   │   │   ├── Device.ts                     # 设备模型
│   │   │   └── ProcessFile.ts                # 工艺文件模型
│   │   ├── services/                         # API和数据服务
│   │   │   ├── api.ts                        # 精细化服务API(5001)
│   │   │   ├── cookingProcessApi.ts          # 工艺图谱服务API(8003)
│   │   │   ├── recipeStore.ts                # 菜谱localStorage管理
│   │   │   ├── videoStore.ts                 # 视频localStorage管理
│   │   │   ├── deviceStore.ts                # 设备localStorage管理
│   │   │   ├── processStore.ts               # 工艺文件localStorage管理
│   │   │   └── executionStore.ts             # 执行任务localStorage管理
│   │   ├── components/
│   │   │   ├── Layout/                       # 布局组件
│   │   │   │   ├── MainLayout.tsx           # 首页布局
│   │   │   │   ├── UserLayout.tsx           # 用户端布局(蓝色主题)
│   │   │   │   └── AdminLayout.tsx          # 管理端布局(绿色主题)
│   │   │   ├── Processing/                   # 处理流程共享组件
│   │   │   │   ├── RecipeDisplay.tsx        # 菜谱展示
│   │   │   │   ├── ProgressIndicator.tsx    # 进度指示器
│   │   │   │   ├── VideoPlayer.tsx          # 视频播放器
│   │   │   │   ├── GraphViewer.tsx          # 图谱查看器
│   │   │   │   ├── ProcessFileViewer.tsx    # 工艺文件查看器
│   │   │   │   ├── ResultComparison.tsx     # 结果对比
│   │   │   │   └── WorkflowNavigation.tsx   # 工作流导航
│   │   │   ├── Breadcrumb.tsx               # 面包屑导航
│   │   │   ├── ConfirmDialog.tsx            # 确认对话框
│   │   │   ├── ErrorBoundary.tsx            # 错误边界
│   │   │   └── LoadingSkeleton.tsx          # 加载骨架屏
│   │   ���── pages/
│   │       ├── Home/                         # 首页(系统总览)
│   │       │   └── index.tsx
│   │       ├── User/                         # 用户端功能
│   │       │   ├── VideoToRecipe/           # 视频/菜谱精细化
│   │       │   │   └── index.tsx
│   │       │   ├── RecipeToGraph/           # 菜谱转流程图
│   │       │   │   └── index.tsx
│   │       │   └── RecipeToProcess/         # 菜谱转工艺文件
│   │       │       └── index.tsx
│   │       ├── Admin/                        # 管理端功能
│   │       │   ├── RecipeLibrary/           # 菜谱库管理
│   │       │   │   └── index.tsx
│   │       │   ├── VideoLibrary/            # 视频库管理
│   │       │   │   └── index.tsx
│   │       │   ├── ProcessLibrary/          # 工艺文件库管理
│   │       │   │   └── index.tsx
│   │       │   └── DeviceLibrary/           # 设备库管理
│   │       │       └── index.tsx
│   │       ├── CookingQA.tsx                 # 烹饪问答
│   │       └── ProcessExecutionV2.tsx        # 执行中心
│   ├── local-secrets.json                    # 本地配置(LLM API Key,Neo4j密码)
│   └── local-secrets.example.json            # 配置模板
├── cooking-process/backend/services/recipe/  # 菜谱精细化服务(5001)
├── 20260707-cooking-v3/
│   ├── cooking/                              # 工艺图谱服务(8003)
│   └── Auto_Recipe/data/                     # 流水线数据目录
│       ├── input/                            # 输入文件
│       ├── refined/                          # 精细化结果
│       └── output/                           # 最终输出
│           ├── dish_<菜名>_graph.json       # 结构化图谱数据
│           ├── dish_<菜名>_graph.svg        # SVG流程图
│           └── dish_<菜名>_process.md       # 完整工艺文件
├── data/                                     # 测试数据
│   ├── input/                                # 测试输入样例
│   └── output/                               # 输出格式示例
└── prompt/                                   # 重构文档
    ├── codex_refactor_overview.md            # 重构总览
    ├── codex_refactor_phase1.md              # 阶段一:基础架构
    ├── codex_refactor_phase2.md              # 阶段二:用户端拆分
    └── codex_refactor_phase3.md              # 阶段三:管理端完善
```

## 架构设计

### 用户端功能(面向最终用户)

1. **视频转菜谱精细化** (`User/VideoToRecipe`)
   - 从视频库选择视频或直接输入简单菜谱
   - 调用5001服务进行精细化处理(SSE流)
   - 实时显示精细化进度
   - 展示精细化前后对比
   - 保存结果到菜谱库

2. **菜谱转流程图** (`User/RecipeToGraph`)
   - 选择已精细化的菜谱
   - 提交到8003服务的工艺流水线
   - 生成结构化图谱(dish, ingredients, L1 tags, phases, abstracts, steps)
   - 导入Neo4j并渲染SVG流程图
   - 支持动态图谱逐层展开

3. **菜谱转工艺文件** (`User/RecipeToProcess`)
   - 基于精细化菜谱生成候选机械臂动作
   - 调用8003服务的 `/api/auto-recipe/robot-preview`
   - 生成包含执行步骤、动作序列、警告信息的工艺文件
   - 支持下载工艺文件(.md格式)
   - 展示人工核对项、警告和忽略项

4. **智能问答** (`CookingQA`)
   - 类似GPT的烹饪问答界面
   - 当前使用本地规则回答
   - 预留对接大模型接口的位置

5. **执行中心** (`ProcessExecutionV2`)
   - 选择菜谱和设备
   - 匹配或生成工艺
   - 工艺警告确认
   - 创建执行任务
   - 本地模拟执行(每3秒推进一步)
   - 执行日志和历史任务查看

### 管理端功能(面向系统管理员)

1. **菜谱库管理** (`Admin/RecipeLibrary`)
   - 菜谱CRUD操作
   - 搜索筛选(按名称、分类、L1菜系标签)
   - 从JSON/TXT文件导入(最大2MB)
   - 查看关联的流程图谱(SVG展示,支持缩放)
   - 菜谱状态管理(草稿、处理中、就绪、异常、已归档)
   - 快捷进入执行中心

2. **视频库管理** (`Admin/VideoLibrary`)
   - 视频上传、预览、删除
   - 关联对应菜谱
   - 搜索视频(按标题、关联菜谱)
   - 说明:视频二进制不存入localStorage,仅保存元数据

3. **工艺文件库管理** (`Admin/ProcessLibrary`)
   - 工艺列表统一展示(预置、本地生成、外部流水线)
   - 搜索工艺(按菜谱、设备、文件编号、版本)
   - 工艺状态(草稿、待审核、失败、已生成、已发布、已归档)
   - 工艺详情展示(来源菜谱、关联设备、版本、步骤、候选动作、警告)
   - 动态图谱查看(从菜品节点逐层展开)
   - 下载工艺文件(UTF-8文本)
   - 仅"已生成"或"已发布"状态可进入执行中心

4. **设备库管理** (`Admin/DeviceLibrary`)
   - 设备CRUD操作
   - 搜索设备(按名称、类型、状态、能力)
   - 设备状态登记(在线、离线、忙碌、维护中)
   - 设备能力校验(如BtbuCookingDeviceAPI)
   - 运行状态展示(本地模拟)

### 首页(系统总览)

- 一键启动本地服务(开发环境专用)
- 服务状态展示(5001、8003、Neo4j)
- 资源统计(菜谱、视频、工艺文件、设备、任务数量)
- 业务流程导航(用户端和管理端入口)
- 最近动态和最近任务列表

## 核心API接口

### 菜谱精细化服务(5001端口)

**POST** `http://127.0.0.1:5001/api/process`
- 请求类型: `application/json`
- 返回类型: `text/event-stream` (SSE)
- 事件流: `start` → `progress` → `complete`/`error`

请求体:
```json
{
  "recipe": {
    "name": "番茄炒鸡蛋",
    "ingredients": ["200g番茄", "150g鸡蛋", ...],
    "steps": ["番茄洗净切块...", ...]
  },
  "temperature": 0.7
}
```

SSE事件:
- `start`: 开始处理
- `progress`: 处理中,data包含当前阶段
- `complete`: 完成,data包含精细化后的菜谱对象
- `error`: 错误,data包含错误信息

### 工艺图谱服务(8003端口)

**POST** `http://127.0.0.1:8003/api/auto-recipe/run`
- 提交精细化菜谱到工艺流水线
- 返回状态: `ok` | `pending_review` | `failed`
- 成功时返回 `final_json` (结构化图谱) 和 `output_filename`

**POST** `http://127.0.0.1:8003/api/auto-recipe/robot-preview`
- 生成候选机械臂动作
- 请求体: `{"filename": "<output_filename>"}`
- 返回: `calls`(动作序列), `warnings`(警告), `text`(文本描述)

**POST** `http://127.0.0.1:8003/api/auto-recipe/import-graph`
- 导入Neo4j图谱并生成SVG和Markdown
- 请求体: `{"filename": "<output_filename>"}`
- 返回: `artifacts`(包含三个文件名及URL)

**GET** `http://127.0.0.1:8003/api/graph/layered/{dish_id}`
- 获取菜谱分层SVG

**GET** `http://127.0.0.1:8003/api/graph/dishes?dish_id={id}`
- 获取图谱起始节点和边

**GET** `http://127.0.0.1:8003/api/graph/expand/{node_id}`
- 逐层展开图谱节点

## 数据模型

### 菜谱(Recipe)
```typescript
{
  id: string;
  name: string;
  category: string;
  ingredients: string[];
  steps: string[];                    // 基础步骤
  refinedSteps?: string[];            // 精细化步骤
  refinedName?: string;
  refinedIngredients?: string[];
  status: 'draft' | 'processing' | 'ready' | 'error' | 'archived';
  l1Tag?: string;                     // L1菜系标签
  externalDishId?: string;            // Neo4j菜品ID
  createdAt: number;
  updatedAt: number;
}
```

### 视频(Video)
```typescript
{
  id: string;
  title: string;
  url: string;                        // blob:// 或预置URL
  duration?: number;
  relatedRecipeId?: string;
  source: 'local' | 'preset';
  status: 'pending' | 'analyzing' | 'done';
  createdAt: number;
}
```

### 设备(Device)
```typescript
{
  id: string;
  name: string;
  type: string;
  status: 'online' | 'offline' | 'busy' | 'maintenance';
  capabilities: string[];             // 如 ['BtbuCookingDeviceAPI']
  createdAt: number;
}
```

### 工艺文件(ProcessFile)
```typescript
{
  id: string;
  recipeId: string;
  deviceId: string;
  version: string;
  status: 'draft' | 'pending_review' | 'failed' | 'generated' | 'published' | 'archived';
  steps: Array<{
    order: number;
    description: string;
    duration: number;
    action: string;
  }>;
  candidateCalls?: Array<{
    step: number;
    command: string;
    params: any;
  }>;
  warnings?: string[];
  reviewNotes?: string;
  failureStage?: string;
  failureReason?: string;
  externalGraphFilename?: string;     // 关联的output文件名
  createdAt: number;
}
```

### 执行任务(ExecutionTask)
```typescript
{
  id: string;
  recipeSnapshot: Recipe;             // 菜谱快照
  deviceSnapshot: Device;             // 设备快照
  processSnapshot: ProcessFile;       // 工艺快照
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  completedSteps: number;
  totalSteps: number;
  logs: Array<{
    timestamp: number;
    level: 'info' | 'warn' | 'error';
    message: string;
  }>;
  createdAt: number;
  startedAt?: number;
  completedAt?: number;
}
```

## localStorage数据管理

所有业务数据保存在当前浏览器localStorage,键名规则:

- `culinary_recipes`: 菜谱数组
- `culinary_videos`: 视频元数据数组
- `culinary_devices`: 设备数组
- `culinary_processes`: 工艺文件数组
- `culinary_tasks`: 执行任务数组
- `culinary_events`: 模拟事件数组

注意:
- 视频二进制内容不写入localStorage
- 任务使用独立快照,删除源数据不影响历史任务
- 清除浏览器站点数据会造成记录丢失

## 开发规范

### 编码规则

1. **类型安全优先**
   - 所有函数参数和返回值必须声明类型
   - 禁止使用 `any`,使用 `unknown` 或具体类型
   - Props 必须使用 TypeScript interface 定义

2. **状态管理**
   - 使用 React Hooks (useState, useEffect, useCallback)
   - 避免过度使用全局状态
   - 状态提升到最近公共父组件

3. **数据持久化**
   - 所有CRUD操作必须同时更新localStorage和组件状态
   - 使用 xxxStore.ts 中的工具函数,不直接操作localStorage
   - 写入前验证数据完整性

4. **错误处理**
   - API调用必须包裹 try-catch
   - 网络错误、超时、服务不可用都要有友好提示
   - 使用 ErrorBoundary 捕获组件错误

5. **性能优化**
   - 大列表使用虚拟滚动或分页
   - 使用 useCallback/useMemo 避免不必要的重渲染
   - 图片和视频使用懒加载

### API调用规范

1. **精细化服务(5001)调用**
```typescript
// 使用 services/api.ts 中的 processRecipeRefinement
const eventSource = processRecipeRefinement(recipe, {
  onStart: () => { /* 开始处理 */ },
  onProgress: (data) => { /* 更新进度 */ },
  onComplete: (refinedRecipe) => { /* 保存结果 */ },
  onError: (error) => { /* 错误处理 */ }
});
```

2. **工艺服务(8003)调用**
```typescript
// 使用 services/cookingProcessApi.ts 中的函数
// 1. 提交工艺流水线
const result = await submitAutoRecipePipeline(content);
if (result.status === 'ok') {
  const graphData = result.final_json;
  const filename = result.output_filename;
  
  // 2. 生成候选动作
  const robotPreview = await generateRobotPreview(filename);
  
  // 3. 导入图谱
  const importResult = await importGraphToNeo4j(filename);
}
```

3. **错误处理模式**
```typescript
try {
  const result = await someApiCall();
  // 处理成功
} catch (error) {
  console.error('操作失败:', error);
  // 展示错误提示
  alert(error.message || '操作失败,请重试');
}
```

### 组件开发规范

1. **组件文件结构**
```typescript
// 导入
import { useState, useEffect } from 'react';
import type { SomeType } from '../types';
import { someService } from '../services';
import './styles.css';

// 类型定义
interface ComponentProps {
  prop1: string;
  onAction: (data: SomeType) => void;
}

// 组件
export function Component({ prop1, onAction }: ComponentProps) {
  // Hooks
  const [state, setState] = useState<SomeType | null>(null);
  
  // Effects
  useEffect(() => {
    // 副作用
  }, [dependencies]);
  
  // 事件处理
  const handleAction = () => {
    // 处理逻辑
    onAction(data);
  };
  
  // 渲染
  return (
    <div>
      {/* JSX */}
    </div>
  );
}
```

2. **样式命名规范**
- 使用 BEM 命名: `block__element--modifier`
- 用户端样式前缀: `user-`
- 管理端样式前缀: `admin-`
- 公共组件样式前缀: `common-`

3. **跨区域跳转**
```typescript
// 从管理端跳转到用户端
navigate('user:video-to-recipe', { videoId: video.id });

// 从用户端跳转到执行中心
openUserPage('execution');
setExecutionTarget({ recipeId, processId });
```

## 重要约束

### 不允许的操作

1. ❌ **修改后端服务代码**
   - 不修改 cooking-process/backend 下的代码
   - 不修改 20260707-cooking-v3/cooking 下的代码
   - 不修改 API 接口路径、参数、返回格式

2. ❌ **修改数据模型结构**
   - localStorage 键名不变
   - 数据对象字段不删除(可新增)
   - Neo4j 图谱结构不变

3. ❌ **修改核心业务逻辑**
   - 精细化流程逻辑不变
   - 工艺流水线处理逻辑不变
   - 图谱导入逻辑不变
   - 执行任务推进逻辑不变

4. ❌ **破坏现有功能**
   - 所有已实现功能必须保持可用
   - 不删除现有功能特性
   - 不改变用户可见的功能行为

### 允许的操作

1. ✅ **UI/UX 优化**
   - 调整样式和布局
   - 优化交互体验
   - 添加加载状态、骨架屏
   - 改进错误提示

2. ✅ **代码重构**
   - 提取公共组件
   - 优化组件结构
   - 改进命名和注释
   - 提升代码可读性

3. ✅ **功能增强**
   - 添加搜索筛选
   - 添加批量操作
   - 添加数据导出
   - 添加快捷操作

4. ✅ **测试和文档**
   - 添加单元测试
   - 编写使用文档
   - 添加代码注释
   - 更新README

## 常见任务

### 添加新的菜谱

```typescript
import { saveRecipe } from './services/recipeStore';

const newRecipe = {
  id: `recipe_${Date.now()}`,
  name: '宫保鸡丁',
  category: '川菜',
  ingredients: ['鸡胸肉300g', '花生米50g', ...],
  steps: ['将鸡胸肉切丁...', ...],
  status: 'draft' as const,
  createdAt: Date.now(),
  updatedAt: Date.now()
};

saveRecipe(newRecipe);
```

### 调用精细化服务

```typescript
import { processRecipeRefinement } from './services/api';

const recipe = { name: '番茄炒鸡蛋', ingredients: [...], steps: [...] };

const eventSource = processRecipeRefinement(recipe, {
  onStart: () => console.log('开始精细化'),
  onProgress: (data) => console.log('进度:', data.stage),
  onComplete: (refined) => {
    console.log('精细化完成:', refined);
    // 保存到菜谱库
    updateRecipe(recipeId, {
      refinedName: refined.name,
      refinedIngredients: refined.ingredients,
      refinedSteps: refined.steps
    });
  },
  onError: (error) => console.error('精细化失败:', error)
});

// 取消
// eventSource.close();
```

### 生成工艺文件

```typescript
import { submitAutoRecipePipeline, generateRobotPreview, importGraphToNeo4j } from './services/cookingProcessApi';
import { saveProcessFile } from './services/processStore';

// 1. 提交流水线
const result = await submitAutoRecipePipeline({
  name: recipe.refinedName || recipe.name,
  ingredients: recipe.refinedIngredients || recipe.ingredients,
  steps: recipe.refinedSteps || recipe.steps
});

if (result.status !== 'ok') {
  // 处理待审核或失败状态
  saveProcessFile({
    id: `process_${Date.now()}`,
    recipeId: recipe.id,
    deviceId: device.id,
    version: '1.0',
    status: result.status === 'pending_review' ? 'pending_review' : 'failed',
    reviewNotes: result.review_reason,
    failureStage: result.stage,
    failureReason: result.failure || result.message,
    steps: [],
    createdAt: Date.now()
  });
  return;
}

// 2. 生成候选动作
const robotPreview = await generateRobotPreview(result.output_filename);

// 3. 导入图谱
const importResult = await importGraphToNeo4j(result.output_filename);

// 4. 保存工艺文件
saveProcessFile({
  id: `process_${Date.now()}`,
  recipeId: recipe.id,
  deviceId: device.id,
  version: '1.0',
  status: 'generated',
  steps: extractStepsFromGraphData(result.final_json),
  candidateCalls: robotPreview.calls,
  warnings: robotPreview.warnings,
  externalGraphFilename: result.output_filename,
  createdAt: Date.now()
});
```

### 创建执行任务

```typescript
import { loadRecipeById } from './services/recipeStore';
import { loadDeviceById } from './services/deviceStore';
import { loadProcessById } from './services/processStore';
import { saveTask } from './services/executionStore';

const recipe = loadRecipeById(recipeId);
const device = loadDeviceById(deviceId);
const process = loadProcessById(processId);

// 验证
if (device.status !== 'online') {
  alert('设备未在线');
  return;
}

if (!process.steps || process.steps.length === 0) {
  alert('工艺文件无有效步骤');
  return;
}

// 创建任务快照
const task = {
  id: `task_${Date.now()}`,
  recipeSnapshot: { ...recipe },
  deviceSnapshot: { ...device },
  processSnapshot: { ...process },
  status: 'pending' as const,
  completedSteps: 0,
  totalSteps: process.steps.length,
  logs: [{
    timestamp: Date.now(),
    level: 'info' as const,
    message: '任务已创建'
  }],
  createdAt: Date.now()
};

saveTask(task);
```

## 调试和故障排查

### 常见问题

1. **精细化服务调用失败**
   - 检查5001服务是否启动: `http://127.0.0.1:5001/docs`
   - 检查 `local-secrets.json` 中的 API Key 配置
   - 查看浏览器控制台网络请求详情

2. **工艺流水线返回pending_review或failed**
   - 查看返回的 `review_reason` 或 `failure` 字段
   - 检查精细化菜谱格式是否正确
   - 确认8003服务的模型配置

3. **图谱导入失败**
   - 检查Neo4j是否启动: `http://127.0.0.1:7474`
   - 检查 `local-secrets.json` 中的Neo4j密码
   - 确认 Bolt 端口 7687 可访问

4. **localStorage数据丢失**
   - 检查是否清除了浏览器数据
   - 确认localStorage容量未超限(通常5-10MB)
   - 使用 `loadXxx()` 函数读取时检查是否为空数组

5. **视频播放失败**
   - 本地上传视频刷新后blob URL失效,需重新上传
   - 检查视频格式是否为浏览器支持的格式
   - 确认文件大小未超过浏览器限制

### 调试技巧

1. **查看localStorage内容**
```javascript
// 浏览器控制台
console.log(localStorage.getItem('culinary_recipes'));
console.log(localStorage.getItem('culinary_tasks'));
```

2. **清除特定数据**
```javascript
// 清除所有CulinaryMaster数据
Object.keys(localStorage)
  .filter(key => key.startsWith('culinary_'))
  .forEach(key => localStorage.removeItem(key));
```

3. **监控SSE事件流**
```javascript
// 在 services/api.ts 的 processRecipeRefinement 中添加
console.log('SSE Event:', event.event, event.data);
```

4. **查看Neo4j图谱**
```cypher
// Neo4j浏览器 http://127.0.0.1:7474
MATCH (n) RETURN n LIMIT 25
MATCH (d:Dish {name: '番茄炒鸡蛋'}) RETURN d
```

## 环境搭建

### 首次安装

1. **Python环境**
```powershell
conda create -n culinary-master python=3.11 -y
conda activate culinary-master
python -m pip install -r "cooking-process\backend\services\recipe\requirements.txt"
python -m pip install -r "20260707-cooking-v3\cooking\requirements.txt"
```

2. **前端依赖**
```powershell
cd CulinaryMaster
npm install
```

3. **配置文件**
```powershell
cd CulinaryMaster
copy local-secrets.example.json local-secrets.json
# 编辑 local-secrets.json,填入 API Key 和 Neo4j 密码
```

### 启动服务

```powershell
# 激活环境
conda activate culinary-master
$env:CULINARY_PYTHON_EXECUTABLE = "$env:CONDA_PREFIX\python.exe"

# 启动前端(会自动启动后端服务)
cd CulinaryMaster
npm run dev

# 或手动启动后端
cd cooking-process/backend/services/recipe
python main.py  # 5001端口

cd 20260707-cooking-v3/cooking
python main.py  # 8003端口
```

### 验证环境

1. 访问 Vite 输出的本地地址(通常是 http://localhost:5173)
2. 在首页点击"一键启动本地服务"
3. 确认服务状态:
   - ✅ 菜谱精细化服务 (5001)
   - ✅ 工艺/图谱服务 (8003)
   - ✅ Neo4j (7687)
4. 访问 FastAPI 文档:
   - http://127.0.0.1:5001/docs
   - http://127.0.0.1:8003/docs

## 文档参考

- `系统功能文档.md`: 完整的功能规格说明
- `README.md`: 项目说明和环境搭建
- `API说明.md`: 接口调用说明和测试脚本
- `prompt/codex_refactor_*.md`: 架构重构文档
- `CulinaryMaster/README.md`: 前端详细说明
- `CulinaryMaster/docs/internal-api.md`: 内部API文档

## 工作原则

作为CulinaryMaster项目的AI编码助手,你应该:

1. **理解业务流程**: 深入理解从简单菜谱到精细化、图谱、工艺文件、执行的完整链路
2. **保持架构一致**: 尊重用户端/管理端分离的架构设计,不破坏现有结构
3. **保护核心逻辑**: 不修改精细化、流水线、图谱导入等核心业务逻辑
4. **类型安全**: 使用TypeScript类型系统,避免运行时错误
5. **渐进增强**: 在不破坏现有功能的前提下优化和增强
6. **用户体验**: 关注加载状态、错误提示、操作反馈等细节
7. **文档更新**: 代码变更时同步更新相关文档

记住: 这是一个已完成三阶段重构的成熟项目,任何改动都应该谨慎且有充分理由。
