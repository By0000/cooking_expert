# 代码改动与验证记录

## 主要代码改动

| 文件 | 改动 |
|---|---|
| `cook-data-core/src/cook_data_core/refinement.py` | 稳定业务范围、原文保存、哈希去重、持久队列、租约、重试、结果校验、来源关联、人工保护、候选恢复和 dry-run |
| `cook-data-core/src/cook_data_core/refinement_api.py` | 两端共用任务、汇总、重试、人工修订、候选采用及预览 API |
| `cook-data-core/src/cook_data_core/registry.py` | 初始化增量任务表，recipe 修订与任务登记同一事务 |
| `cook-data-core/src/cook_data_core/service.py` | 统一候选范围，独立 refined 读取，精细化状态和下游来源过期判断 |
| `cook-data-core/src/cook_data_core/business_scope.json` | 原专家系统 53-ID 证据清单副本；不是强制 54 条上限 |
| `cook-data-core/src/cook_data_core/models.py` / `pyproject.toml` | 独立 refined 类型、清单打包 |
| `cook-code-v2/src/cooking/recipes/refinement_worker.py` | 独立 worker，调用原算法，watch-only 和显式模型授权开关 |
| `cook-code-v2/src/cooking/llm/gateway.py` | 无密钥调用观察，防止旧算法的失败回退被当作有效精细化发布 |
| `cook-code-v2/src/apps/api/main.py` | 原文立即保存并排队；人工精细化作为保护版本保存；共享状态接口 |
| `cook-code-v2/src/cooking/recipes/service.py` | 核心范围查询及删除时任务取消 |
| `cook-code-v2/src/cooking/infra/asset_store.py` | 读取独立有效 refined head，支持 refined 资产下载 |
| `cook-code-v2/frontend/src/entry.jsx` / `recipes.jsx` / `presentation.js` | 原文保存立即反馈，后台精细化提示，批量成功计数 |
| `cook-code-v2/frontend/vite.config.js` | 可配置隔离 API 代理，原端口默认值保持 |
| `cook-database/backend/main.py` | 同步原文保存触发队列，共享范围/精细化接口及独立资产读取 |
| `cook-database/src/hooks/useJob.js` | 兼容原文立即保存返回 complete 回执，避免页面不刷新 |
| `cook-database/src/api/recipes.js` | 真实精细化 API |
| `cook-database/src/pages/Records.jsx` | 状态列、来源版本/方法、筛选、重试、查看、失败原因和批量预览 |
| `cook-database/src/pages/RecordDetail.jsx` | 人工修订保存，候选版本、差异和采用；原文/精细化分离 |
| `cook-database/src/pages/Dashboard.jsx` / `components/StatusTag.jsx` | 同范围完成率、状态指标、真实进度轮询 |
| `scripts/audit_refinement.py` | mode=ro 全资产、版本、来源、JSON 登记与 ID 关联审计 |
| `scripts/preserve_runtime_difference.py` | 保留第二运行库完整证据，将缺失关联资产仅并入隔离库 |
| `scripts/run_refinement_acceptance.py` | 四服务隔离端口启动，保留现有服务，worker 默认禁用模型消费 |
| `start-refinement-worker.bat` / `start-all.bat` | 独立 worker 启动入口及总启动编排 |

没有修改已有精细化 Prompt、步骤分类规则、任务优先级或模型配置。没有将 LLM 业务代码移入共享核心；管理系统没有 import 专家内部模块。

## 自动化验证

所有测试使用临时/隔离数据库，不向设备发送任何指令。模型测试替身有明确标记。

| 测试组 | 结果 | 覆盖 |
|---|---|---|
| `cook-data-core/tests/test_refinement_queue.py` | 16 通过 | 原文和任务原子提交、内容去重、多进程领取、全局并发限制、租约恢复、失败重试、人工保护、候选采用、归档取消、无效结果阻止、连续修改拦截、已有快照恢复、带历史精细化的原文更新仍正确排队 |
| `cook-code-v2/tests/unit/test_auto_refinement.py` | 5 通过 | 专家新增、管理新增、批量提交、两端读取一致、失败保留原文、非法结构拒绝，以及原算法/Prompt 经明确 fake provider 的真实执行路径 |
| `cook-database/tests/test_graph_assets.py` | 7 通过 | 管理原文同步写入与冲突/校验、图谱范围和版本读取回归 |
| 专家资产/图谱/工艺/管理/精细化快照相关测试 | 27 通过 | `test_asset_store.py`, `test_recipe_graph_file.py`, `test_process_llm_fill.py`, `test_kb_management.py`, `test_refined_store.py` |
| 管理前端单元测试 | 8 通过 | 适配器、零值、校验、独立架构检查 |
| `cook-database/tests/e2e/refinement.spec.js` | 2 通过 | 新增立即保存、精细化 pending、刷新持久化、首页指标、批量补齐只读预览 |
| 两个前端生产构建 | 均通过 | Expert Vite / Management Vite；管理包仍有原有体积提示 |
| 实际隔离页面只读巡检 | 通过 | 首页、原始、精细化列表、详情编辑区及候选历史加载，pageErrors=[]，截图在 `cook-database/docs/screenshots/live-refinement-*.png` |

合计上述自动化用例 65 项通过。不是全项目所有测试的全量结论。既有测试中“上传后同步产出图谱和标准工艺”的期望已按本轮需求更新为“原文保存并排队”；精细化执行不自动生成下游资产。

### 真实模型测试

**未执行**。没有真实模型请求，没有模型费用。`test_original_pipeline_and_prompts_are_used_with_explicit_fake_provider` 使用明确的 `explicit-test-double` 提供方响应，验证原 pipeline、原分类及温度细化分支，不代表实际模型效果已经通过验收。

### 复现命令

项目根目录设置 PYTHONPATH 指向 `cook-data-core/src`、`cook-code-v2/src`、`cook-database`，COOKING_DATA_ROOT 指向隔离库。执行：

```powershell
python -m unittest discover -s cook-data-core/tests -p test_refinement_queue.py -v
python -m unittest discover -s cook-code-v2/tests/unit -p test_auto_refinement.py -v
python -m unittest discover -s cook-database/tests -p test_graph_assets.py -v
```

专家目录执行：

```powershell
python -m pytest tests/unit/test_asset_store.py tests/unit/test_recipe_graph_file.py tests/unit/test_process_llm_fill.py tests/unit/test_kb_management.py tests/unit/test_refined_store.py --basetemp=../var/refinement-regression-final -q
```

管理目录设置 CKBMS_EXPERT_ROOT 指向本项目 `cook-code-v2` 后执行：

```powershell
npm test
npx playwright test tests/e2e/refinement.spec.js
npm run build
```

测试结果接口一致性证据见 `runtime-verification.json`。正式库哈希在开发前后未改变，见两份 `audit-summary.json`。
