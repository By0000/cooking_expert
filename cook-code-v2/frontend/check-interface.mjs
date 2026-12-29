import assert from 'node:assert/strict';
import { createServer } from 'vite';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { fileURLToPath } from 'node:url';
import { readFile } from 'node:fs/promises';

const server = await createServer({ root: fileURLToPath(new URL('.', import.meta.url)), server: { middlewareMode: true }, appType: 'custom' });
const apiBase = process.env.COOKING_CHECK_API || 'http://127.0.0.1:8003';
try {
  const { App } = await server.ssrLoadModule('/src/main.jsx');
  const components = await server.ssrLoadModule('/src/components.jsx');
  const presentation = await server.ssrLoadModule('/src/presentation.js');
  const recipes = await server.ssrLoadModule('/src/recipes.jsx');
  const recipesModule = recipes;
  const reviews = await server.ssrLoadModule('/src/reviews.jsx');
  const graphUI = await server.ssrLoadModule('/src/graph.jsx');
  const processUI = await server.ssrLoadModule('/src/process.jsx');
  const diffUI = await server.ssrLoadModule('/src/recipe-diff.jsx');
  const legacyPages = await server.ssrLoadModule('/src/legacy-pages.jsx');
  const catalog = await server.ssrLoadModule('/src/catalog.js');
  const graphSource = await server.ssrLoadModule('/src/graph-source.js');
  const layeredUI = await server.ssrLoadModule('/src/layered.jsx');
  function check(name, element) {
    const html = renderToStaticMarkup(element);
    // Original protocol data stays verbatim; only UI prose must be translated.
    const prose = html.replace(/<(pre|code|p)\b[^>]*class="[^"]*\bliteral-data\b[^"]*"[^>]*>[\s\S]*?<\/\1>/g, '');
    const visible = prose.replace(/<[^>]*>/g, '').replace(/&[a-zA-Z0-9#]+;/g, '').replace(/\b(?:V2|JSON)\b/g, '');
    assert(!/[a-zA-Z]/.test(visible), `${name} contains untranslated visible text: ${visible}`);
    assert(/[\u3400-\u9fff]/.test(visible), `${name} has no Chinese content`);
    console.log(`通过：${name}`);
  }
  const dataUI=await server.ssrLoadModule('/src/user-data.js')
  const pipelineUI=await server.ssrLoadModule('/src/pipeline-pages.jsx');
  assert.equal(pipelineUI.processDeviceType('openfire'), 'openfire');
  assert.equal(pipelineUI.processDeviceType('btbu'), 'robot');
  assert.equal(pipelineUI.processDeviceType('midea'), 'midea');
  assert.equal(pipelineUI.processDeviceType('unknown'), 'unknown');
  const filterFixture = [{recipe_id:'dish_宫保鸡丁',asset_state:'legacy',name:'历史菜'},
    {recipe_id:'dish_冬笋炒肉丝',asset_state:'valid',name:'有效菜'},
    {recipe_id:'dish_腐竹炒肉片',asset_state:'valid',name:'新增菜'},
    {recipe_id:'33',asset_state:'legacy',name:'历史归档'},
    {recipe_id:'dish_deleted',asset_state:'deleted',deleted:true,status:'HIT',name:'回收站菜'}];
  assert.deepEqual(catalog.workspaceRecipes(filterFixture).map(r=>r.recipe_id), ['dish_冬笋炒肉丝','dish_腐竹炒肉片']);
  assert.equal(catalog.catalogRecipes(filterFixture).length, 2);
  assert.deepEqual(catalog.managedRecipes(filterFixture).map(r=>r.recipe_id), ['dish_宫保鸡丁','dish_冬笋炒肉丝','dish_腐竹炒肉片','dish_deleted']);
  assert.equal(presentation.recipeCompileStep('refine'), '① 精细化菜谱');
  assert.equal(presentation.recipeCompileStep('structure'), '② 图谱生成');
  assert.equal(presentation.recipeCompileStep('process'), '③ 标准工艺生成');
  const completed = renderToStaticMarkup(React.createElement(recipes.Outcome, { result: { status: 'MISS', recipe_id: 'dish_test' } }));
  assert(completed.includes('三份文件已保存') && completed.includes('下载精细化菜谱') && completed.includes('下载图谱') && completed.includes('下载标准工艺'));
  const importer = renderToStaticMarkup(React.createElement(recipes.RecipeImportPanel, {}));
  assert(importer.includes(presentation.recipeCompileSteps));
  assert.equal(dataUI.refinedRecipe({layers:{raw:'切丝',canonical:{steps:['切丝']}}}),null)
  assert.deepEqual(dataUI.simpleRecipe({layers:{raw:{raw:['切丝']}}}).steps,['切丝'])
  assert.deepEqual([...catalog.RECIPE_IDS],JSON.parse(await readFile(new URL('../config/scope_53.json',import.meta.url),'utf8')))
  const pageNames = { home: '首页', replica: '烹饪大师复刻', videos: '视频库', compile: '菜谱录入', agent: '智能问答', recipes: '菜谱库', files: '工艺文件库', 'execution-files': '执行文件库', devices: '设备库', process: '工艺查询', graph: '流程查询', execution: '执行中心', settings: '系统配置' };
  for (const name of Object.keys(pageNames)) {
    globalThis.location = { hash: `#${name}` };
    if (name === 'files' || name === 'execution-files') {
      const html = renderToStaticMarkup(React.createElement(App));
      assert(html.includes(name === 'files' ? '标准工艺列表' : '执行文件列表'));
      assert.match(html, /菜谱库.*视频库.*工艺文件库.*执行文件库.*设备库/s);
    }
    const sections={
      replica:['简单菜谱','精细化菜谱','生成精细化菜谱','视频播放','处理前后对照'],
      graph:['上传 / 新建菜谱','批量导入','菜谱输入','生成流程图'],
      process:['选择菜谱和设备','生成工艺文件','选择菜谱和设备并生成工艺文件'],
      execution:['任务准备','任务记录','等待设备接入','执行日志']
    }
    if(sections[name]){
      const html=renderToStaticMarkup(React.createElement(App))
      for(const title of sections[name])assert(html.includes(title),title)
      if(name==='execution')assert.doesNotMatch(html,/开始执行|已完成|执行中(?!心)|进行中|已下发/)
      console.log('通过：'+pageNames[name])
    }else check(pageNames[name], React.createElement(App));
  }
  globalThis.location = { hash: '#reviews' };
  check('人工审核页面', React.createElement(App));
  check('菜谱管理筛选', React.createElement(recipes.RecipeLibrary, { onCreate() {}, onSelect() {}, initialRecipes: [{ recipe_id: 'dish_家常菜', name: '家常菜', asset_state: 'valid', freshness: 'current', revision: 2, tags: ['快手'] }] }));
  const managedDetail = { recipe_id: 'dish_家常菜', name: '家常菜', asset_state: 'valid', freshness: 'current', latest_revision: 2,
    metadata: { category: '家常', tags: ['快手'] }, editable: { raw: true, refined: true },
    layers: { raw: { name: '家常菜', ingredients: ['青椒'], steps: ['炒熟装盘'] }, refined: null, canonical: null, process: null } };
  check('四层内容管理', React.createElement(recipes.RecipeDetail, { detail: managedDetail }));
  check('原始内容编辑器', React.createElement(recipes.RecipeEditorModal, { detail: { ...managedDetail, layers: { raw: '青椒切配后炒熟装盘' } }, layer: 'raw' }));
  check('批量文件导入', React.createElement(recipes.RecipeImportPanel));
  check('审核列表', React.createElement(reviews.ReviewQueue, { initialReviews: [{ review_id: 'rv_test', name: '家常菜', status: 'pending_review', issue_count: 1 }] }));
  check('待审核结果入口', React.createElement(recipes.Outcome, { result: { status: 'pending_review', review_id: 'rv_test' } }));
  const sample = {
    status: 'HIT', device_id: 'btbu_robot', requires_review: true, dispatched: false,
    artifact: { payload: { device_type: 'btbu', calls: ['device.deliver_ingredient("冬笋")', 'device.cooking(set_power=1500, is_rotate=True)', 'device.sleep(duration_ms=60000)', 'device.plating()'], warnings: ['s1: unsupported material 冬笋'] } },
  };
  check('设备执行结果', React.createElement(components.ExecutionResult, { result: sample }));
  check('智能问答结果', React.createElement(components.AgentResult, { data: { mode: 'demo_rules', message: '已执行 build_execution，资产状态为 HIT。', tool: 'build_execution', result: sample } }));
  assert.equal(presentation.callText('device.sleep(duration_ms=1500)'), '等待 1.5 秒');
  assert.equal(presentation.recipeName({ recipe_id: 'dish_冬笋炒肉丝' }), '冬笋炒肉丝');
  assert.equal(presentation.requestError({ status: 429 }), '当前任务较多，请等待已有任务结束后重试。');
  assert.equal(catalog.RECIPE_IDS.size, 53);
  const layeredMarkup = renderToStaticMarkup(React.createElement(layeredUI.LayeredRecipeGraph, { recipeId: 'dish_test' }));
  assert(layeredMarkup.includes('旧版分层图') && layeredMarkup.includes('语义关系图（非旧版）'));
  assert(layeredMarkup.includes('下载图谱 JSON'));
  const layeredSource = await readFile(new URL('src/layered.jsx', import.meta.url), 'utf8');
  const entrySource = await readFile(new URL('src/main.jsx', import.meta.url), 'utf8');
  assert(layeredSource.includes("useState('layered')") && layeredSource.includes("'/graph/layered'"));
  assert(!entrySource.includes('const dataGraph ='));
  check('默认旧版分层图入口', React.createElement(layeredUI.LayeredRecipeGraph, { recipeId: 'dish_test' }));
  check('历史兼容非阻断说明', React.createElement(layeredUI.HistoricalTolerances, { tolerances: [
    { code: 'phase_definition', count: 3, examples: ['历史自定义描述'] },
    { code: 'state_category', count: 1, examples: ['状态类别 device 为历史值'] },
    { code: 'depends_on_self', count: 3, examples: ['步骤 s0 依赖自身，原样保留'] },
  ] }));
  assert.equal(catalog.catalogRecipes([{ recipe_id: 'recipe:legacy:c070' }, { recipe_id: 'dish_运行验收测试' }, { recipe_id: 'dish_冬笋炒肉丝' }]).length, 1);
  check('视频会话预览入口', React.createElement(legacyPages.VideoLibrary, { recipes: [], onRecipe() {} }));
  check('执行文件列表入口', React.createElement(legacyPages.ExecutionFileLibrary, { recipes: [], devices: {} }));
  check('工艺文件列表入口', React.createElement(legacyPages.ProcessLibrary, { recipes: [], devices: {} }));
  const declared = graphSource.hierarchyGraph({ recipe_id: 'dish_test', name: '测试菜', tags: [{ dimension: '菜系', value: '家常' }], phases: [{ ord: 1, name: '备菜' }], abstracts: { '1': [{ name: '切配' }] }, steps: { dish_test_ph1_ab0: [{ step_id: 's0', name: '切丝', depends_on: [] }, { step_id: 's1', name: '装盘', depends_on: ['s0', 'missing'] }] } });
  assert.equal(declared.nodes.length, 6);
  assert.equal(declared.relationships.filter(edge => edge.type === 'DEPENDS_ON').length, 1);
  assert.equal(graphUI.graphLayout(declared).layered, true);
  assert.equal(graphSource.hierarchyGraph({ recipe_id: 'unknown' }), null);
  check('明确声明的历史层级视图', React.createElement(graphUI.LayerGraph, { data: declared }));
  check('通用弹窗', React.createElement(components.Modal, { title: '菜谱内容', onClose() {} }, '真实内容'));
  check('确认对话框', React.createElement(components.ConfirmDialog, { open: true, message: '保留历史版本', onConfirm() {}, onCancel() {} }));
  check('面包屑', React.createElement(components.Breadcrumb, { items: [{ label: '首页', onClick() {} }, { label: '菜谱库' }] }));
  check('服务端进度', React.createElement(components.Progress, { value: 40 }));
  check('未知进度', React.createElement(components.Progress));
  check('资源统计', React.createElement(components.StatCard, { title: '有效菜谱', value: 47, unit: '份' }));
  const graphSample = { nodes: [{ label: 'Ingredient', key: '菜', properties: { name: '<蔬菜&>' } }, { label: 'Hyperedge', key: 's0', properties: { step_id: 's0' } }], relationships: [{ type: 'INPUT', from: ['Ingredient', '菜'], to: ['Hyperedge', 's0'], properties: { role: 'input' } }] };
  assert.equal(graphUI.graphLayout(graphSample).layered, false);
  assert.equal(graphUI.graphLayout(graphSample).relationships.length, 1);
  assert.equal(graphUI.graphLayout(graphSample, 1).relationships.length, 0);
  assert(graphUI.graphSVG(graphSample).includes('&lt;蔬菜&amp;&gt;'));
  assert.equal(graphUI.graphLayout({ nodes: graphSample.nodes.map(node => ({ ...node, properties: { ...node.properties, level: 'L4' } })) }).layered, true);
  check('通用图谱与关系明细', React.createElement(graphUI.LayerGraph, { data: graphSample }));
  check('图谱截断提示', React.createElement(graphUI.LayerGraph, { data: graphSample, limit: 1 }));
  check('无四层数据提示', React.createElement(processUI.StepLayers, { data: {} }));
  assert.equal(processUI.executionType({ device_id: '任意编号', payload: {} }, { devices: { 任意编号: { adapter: 'midea' } } }), 'midea');
  assert.equal(processUI.executionType({ device_id: 'btbu_robot' }), '');
  const missingParams = renderToStaticMarkup(React.createElement(processUI.MideaWorkflowViewer, { body: { cooking_workflow: [{ step_id: 's0', action: 'cook', requires_confirmation: true }] } }));
  assert(missingParams.includes('未记录'));
  assert(!missingParams.includes('摄氏度'));
  check('缺失参数的设备工作流', React.createElement(processUI.MideaWorkflowViewer, { body: { cooking_workflow: [{ action: 'cook' }] } }));
  const refined = { ingredients: [], steps: ['切丝', '炒熟'] };
  assert.equal(diffUI.comparisonRows({ steps: ['切丝', '炒制'] }, refined).report.length, 0);
  assert.deepEqual(diffUI.comparisonRows(null, { ...refined, _refine_report: [{ original: '切丝', refined: '切丝' }, { original: '炒制', refined: '炒熟' }, { original: '', refined: '不存在' }] }).report.map(row => row.state), ['retained', 'changed']);
  check('无报告时诚实对照', React.createElement(diffUI.RefineComparison, { raw: { steps: ['切丝', '炒制'] }, refined }));
  try {
    const response = await fetch(apiBase + '/api/recipes', { signal: AbortSignal.timeout(4000) });
    assert(response.ok);
    const recipes = await response.json();
    const confirmed = catalog.catalogRecipes(recipes);
    assert.equal(confirmed.length, 53, 'All confirmed historical recipe identities must be served by V2');
    assert(confirmed.some(row => row.asset_state === 'legacy'), 'Pending historical recipes remain visible');
    if (recipes.length) {
      const id = 'dish_\u51ac\u7b0b\u7092\u8089\u4e1d';
      const get = async path => {
        const response = await fetch(apiBase + path, { signal: AbortSignal.timeout(4000) });
        assert(response.ok);
        return response.json();
      };
      if (process.env.COOKING_CHECK_GRAPH_COMPAT === '1') {
        for (const rid of ['dish_宫保鸡丁', 'dish_西红柿炒鸡蛋', 'dish_冬笋炒肉丝']) {
          const layered = await get('/api/recipes/' + encodeURIComponent(rid) + '/graph/layered');
          assert(layered.svg.startsWith('<svg') && layered.profile === 'historical');
          assert(layered.tolerances.length > 0 && layered.warnings.length === 1);
          assert(!layered.warnings[0].includes('严格合规'));
        }
        console.log('PASS: isolated layered SVG compatibility for three representative recipes');
      }
      const recipe = await get('/api/recipes/' + encodeURIComponent(id));
      const graph = await get('/api/recipes/' + encodeURIComponent(id) + '/graph');
      const devices = await get('/api/devices');
      const workspace = catalog.workspaceRecipes(await get('/api/recipes'));
      assert(workspace.every(r=>r.asset_state==='valid' && !r.deleted));
      assert(workspace.some(r=>r.recipe_id==='dish_腐竹炒肉片'));
      const uploadedDetail=await get('/api/recipes/'+encodeURIComponent('dish_腐竹炒肉片'));
      const managementHTML=renderToStaticMarkup(React.createElement(recipesModule.RecipeLibrary,{initialRecipes:await get('/api/recipes')}));
      assert(managementHTML.includes('腐竹炒肉片'));
      const {ExecutionCenter:CheckedExecutionCenter}=await server.ssrLoadModule('/src/execution.jsx');
      const mixed=await get('/api/recipes');
      for(const Page of [pipelineUI.RecipeToGraph,pipelineUI.RecipeToProcess,CheckedExecutionCenter]){
        const html=renderToStaticMarkup(React.createElement(Page,{recipes:mixed,detail:uploadedDetail,selected:uploadedDetail.recipe_id,devices,device:'openfire_household'}));
        assert(html.includes('腐竹炒肉片'));
        assert(!/<option[^>]*>宫保鸡丁<\/option>/.test(html));
        assert(!/家庭明火炒菜机\s*·\s*(微蒸烤|机械臂)/.test(html));
        if(Page===pipelineUI.RecipeToProcess)assert(!/·\s*(微蒸烤|机械臂)/.test(html));
      }
      const openfireAsset=await get('/api/assets/artifact/'+encodeURIComponent('artifact:dish_冬笋炒肉丝:openfire_household'));
      const openfireHTML=renderToStaticMarkup(React.createElement(pipelineUI.ProcessResultViewer,{type:'openfire',body:openfireAsset.payload.payload,title:'冬笋炒肉丝 · v1',warnings:openfireAsset.payload.payload.warnings}));
      assert(openfireHTML.includes('openfire-workflow-list') && openfireHTML.includes('未绑定资源') && openfireHTML.includes('下载工艺文件'));
      assert(!openfireHTML.includes('微蒸烤'));
      if (process.env.COOKING_CHECK_LIBRARIES) {
        const tags = JSON.parse(await readFile(new URL('../config/identity_tags.json', import.meta.url), 'utf8'));
        const counts = {}, processRecipes = new Set();
        let standards = 0, executions = 0, graphFiles = 0;
        for (const recipe of confirmed) {
          const { versions } = await get('/api/recipes/' + encodeURIComponent(recipe.recipe_id) + '/assets');
          const savedGraphs = versions.filter(v => v.kind === 'artifact' && v.category === 'structured_graph' && v.status === 'valid');
          assert.equal(savedGraphs.length, recipe.asset_state === 'valid' ? 1 : 0, recipe.recipe_id + ' 独立图谱数量');
          graphFiles += savedGraphs.length;
          for (const row of versions) {
            const standard = legacyPages.isStandardProcess(row);
            const execution = legacyPages.isExecutionFile(row);
            assert.equal(standard, row.kind === 'process');
            assert.equal(execution, row.kind === 'artifact' && row.status === 'valid' && (!!row.natural_keys?.device_id || row.category === 'execution'));
            assert(!(standard && execution));
            if (standard) {
              standards++;
              if (row.status === 'valid') processRecipes.add(recipe.recipe_id);
            }
            if (!execution) continue;
            assert.equal(row.status, 'valid', '执行文件库不应出现 legacy 执行文件: ' + recipe.recipe_id);
            executions++;
            const file = await get(row.url);
            const device = row.natural_keys?.device_id || file.payload?.device_id;
            const key = row.status + '/' + device;
            counts[key] = (counts[key] || 0) + 1;
            const html = renderToStaticMarkup(React.createElement(legacyPages.ExecutionDetail, {
              selected: { ...row, recipe }, file, devices, device
            }));
            assert.doesNotMatch(html, /历史\s*归档/);
            assert(html.includes('下载执行文件'));
            const body = file.payload.payload ?? file.payload;
            if (body.calls?.length) assert(html.includes('原始执行函数文本'));
            if (device === 'midea_steam_roast' && body.cooking_workflow?.length) assert(html.includes('midea-workflow-list'));
            if (body.warnings?.length) assert(html.includes('人工核对警告'));
            if (device === 'btbu_robot') {
              const expected = '88.528.909/chufang.001.002.' + tags.dishes[recipe.recipe_id];
              assert.equal(body.tag, expected);
              assert(html.includes('标识标签') && html.includes(expected));
            } else if (device === 'midea_steam_roast') {
              assert.equal(body.tag, undefined);
            } else if (device === 'openfire_household') {
              assert.equal(body.device_type, 'openfire');
              assert.equal(body.tag, undefined);
              assert.equal(body.validation.status, 'PARTIALLY_ADAPTED');
              assert(html.includes('openfire-workflow-list') && html.includes('家庭明火炒菜机') && html.includes('部分适配'));
              for (const field of ['material_bindings', 'equipment_bindings', 'conditions', 'calibration_profiles', 'realization_mappings']) assert(Array.isArray(body[field]));
              const conditions = new Set(body.conditions.map(c => c.condition_id)), seen = new Set();
              for (const step of body.cooking_workflow) {
                for (const field of ['step_id', 'action', 'function_ref', 'executor', 'equipment_refs', 'inputs', 'outputs', 'parameters', 'preconditions', 'completion_condition', 'control', 'binding_status']) assert(Object.hasOwn(step, field));
                assert(step.function_ref.startsWith('OF_'));
                assert(['DEVICE', 'HUMAN', 'HUMAN_DEVICE', 'MULTI_DEVICE', 'UNBOUND'].includes(step.executor));
                assert(['SEQUENTIAL', 'TIME_BASED', 'STATE_BASED', 'CONFIRMATION_BASED', 'HYBRID'].includes(step.control.type));
                assert(['BOUND', 'PARTIALLY_BOUND', 'UNBOUND', 'UNSUPPORTED'].includes(step.binding_status));
                assert(step.completion_condition === null || conditions.has(step.completion_condition));
                assert([...step.preconditions, ...step.depends_on].every(id => seen.has(id)));
                seen.add(step.step_id);
              }
            }
            assert(html.includes('执行文件原文'));
            if (Array.isArray(body?.calls) || Array.isArray(body?.cooking_workflow) || body?.device_type) {
              assert(html.includes('device-process-viewer') && html.includes('有效执行文件'));
            } else {
              assert(html.includes('其他执行文件') && html.includes('无法识别执行文件格式，请查看原文。'));
              assert(!html.includes('device-process-viewer'));
            }
          }
        }
        console.log('文件库核对', { standards, validRecipes: processRecipes.size, executions, counts, graphFiles });
        assert.equal(graphFiles, 47);
        assert.equal(processRecipes.size, 47);
        assert.equal(executions, 51);
        assert.deepEqual(counts, { 'valid/btbu_robot': 29, 'valid/midea_steam_roast': 20, 'valid/openfire_household': 2 });
        assert.equal(Object.keys(devices.devices).length, 3);
        assert.equal(devices.devices.openfire_household.name, '家庭明火炒菜机');
      }

      assert(graph.nodes.length > 0 && graph.relationships.length > 0);
      assert.equal(graphUI.graphLayout(graph).layered, false);
      check('真实菜谱食材', React.createElement(components.Ingredients, { items: recipe.layers.canonical.ingredients }));
      check('真实标准工艺', React.createElement(components.ProcessTree, { node: recipe.layers.process.root_function }));
      check('真实四层步骤', React.createElement(processUI.StepLayers, { data: recipe.layers.process }));
      check('真实菜谱图谱', React.createElement(components.GraphResult, { data: graph }));
      const assetResponse = await fetch(apiBase + '/api/assets/artifact/' + encodeURIComponent('artifact:' + id + ':btbu_robot'), { signal: AbortSignal.timeout(4000) });
      if (assetResponse.ok) {
        const asset = await assetResponse.json();
        check('真实设备工艺', React.createElement(components.ExecutionResult, { result: { status: 'HIT', device_id: 'btbu_robot', artifact: asset.payload } }));
      }
      const midea = await get('/api/assets/artifact/' + encodeURIComponent('artifact:' + id + ':midea_steam_roast'));
      check('真实美的微蒸烤一体机工作流', React.createElement(components.ExecutionResult, { result: { status: 'HIT', device_id: 'midea_steam_roast', dispatched: false, artifact: midea.payload }, devices }));
      const detailed = await get('/api/recipes/' + encodeURIComponent('dish_宫保鸡丁'));
      if(detailed.asset_state==='legacy'){
        const html=renderToStaticMarkup(React.createElement(pipelineUI.RecipeToProcess,{recipes:mixed,detail:detailed,selected:detailed.recipe_id,devices,device:'openfire_household'}));
        assert(html.includes(pipelineUI.legacyProcessNotice));
        assert(!html.includes('生成工艺失败。读取历史工艺'));
      }
      const {Replication}=await server.ssrLoadModule('/src/replica.jsx')
      const {RecipeToGraph,RecipeToProcess}=await server.ssrLoadModule('/src/pipeline-pages.jsx')
      const {ExecutionCenter}=await server.ssrLoadModule('/src/execution.jsx')
      for(const detail of [detailed,recipe]){
        const props={recipes:confirmed,devices,device:'btbu_robot',detail,selected:detail.recipe_id}
        assert(dataUI.simpleRecipe(detail).steps.length>0)
        for(const page of [Replication,RecipeToGraph,RecipeToProcess,ExecutionCenter]){
          const html=renderToStaticMarkup(React.createElement(page,props))
          assert(html.includes(detail.name))
          if(page===RecipeToGraph) assert(html.includes('缺失时自动补生成') && html.includes('生成流程图'));
          if(page===Replication)assert.equal((html.match(/class="replica-dish-card/g)||[]).length,53)
        }
      }
      console.log('通过：四页真实数据渲染与 53 道目录核验')
      check('真实细化报告', React.createElement(diffUI.RefineComparison, { raw: detailed.layers.raw, refined: detailed.layers.refined }));
      assert(diffUI.comparisonRows(detailed.layers.raw, detailed.layers.refined).report.length > 0);
      const versions = await get('/api/recipes/' + encodeURIComponent(id) + '/assets');
      assert(versions.versions.some(item => item.kind === 'artifact'));
      const savedGraph = versions.versions.find(item => item.category === 'structured_graph' && item.status === 'valid');
      if (process.env.COOKING_CHECK_LIBRARIES) {
        assert(savedGraph, 'Valid recipe must have an independent graph file');
        assert.deepEqual((await get(savedGraph.url)).payload, await get('/api/recipes/' + encodeURIComponent(id) + '/graph.json'));
      }
      const archivedGraph = versions.versions.find(item => item.category === 'structured_graph' && item.status === 'legacy');
      assert(archivedGraph, 'Historical graph archive must remain queryable');
      const original = graphSource.decodeLegacyGraph(await get(archivedGraph.url));
      const historical = graphSource.hierarchyGraph(original);
      assert(historical?.nodes.length > 0);
      assert.equal(graphUI.graphLayout(historical).layered, true);
      check('真实历史图谱层级', React.createElement(graphUI.LayerGraph, { data: historical }));
      const home = await fetch(apiBase + '/', { signal: AbortSignal.timeout(4000) });
      assert(home.ok && (await home.text()).includes('id="root"'));
      console.log(`API smoke PASS: ${recipes.length} recipes; graph ${graph.nodes.length} nodes / ${graph.relationships.length} relationships; both device assets readable`);
    }
  } catch (error) {
    if (process.env.COOKING_CHECK_LIBRARIES) throw error;
    if (error instanceof TypeError || error.name === 'TimeoutError') console.log('本地服务未启动，已跳过真实资产展示检查。');
    else throw error;
  }
} finally {
  await server.close();
}
