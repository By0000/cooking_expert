import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { AgentResult, Badge, Breadcrumb, Button, Card, Empty, ExecutionResult, GraphResult, Icon, Ingredients, ProcessTree, Progress, StatCard } from './components.jsx';
import { StepLayers, SavedDeviceProcesses } from './process.jsx';
import { chinese, label, recipeName, requestError, toolNames } from './presentation.js';
import './style.css';
import './legacy/scoped.css';
import './legacy/midea-workflow.css';
import {Replication} from './replica.jsx'
import {RecipeToGraph,RecipeToProcess} from './pipeline-pages.jsx'
import {ExecutionCenter} from './execution.jsx'
import './legacy/home-redesign.css';
import './legacy/libraries.css';
import './legacy/admin-redesign.css';
import './legacy/user-redesign.css';
import './legacy/execution.css';
import './legacy/external-graph.css';
import './replica.css';
import { LayeredRecipeGraph } from './layered.jsx';
import { catalogRecipes, workspaceRecipes, managedRecipes } from './catalog.js';
import { LegacyHome, VideoLibrary, DeviceLibrary, ProcessLibrary, ExecutionFileLibrary, InterfacePlaceholder } from './legacy-pages.jsx';
import { api } from './api.js';
import { RecipeLibrary, RecipeDetail, RecipeImportPanel, Outcome } from './recipes.jsx';
import { ReviewQueue } from './reviews.jsx';
import { KnowledgeBase } from './knowledge-base.jsx';

const pages = {
  home: { title: '首页', icon: 'home', section: '首页' },
  replica: { title: '烹饪大师复刻', icon: 'video', section: '用户功能', description: '视频转菜谱接口接入位置，保留流程入口。' },
  videos: { title: '视频库', icon: 'video', section: '管理功能', description: '管理视频样本并选择它对应的菜谱；本地上传仅在当前浏览器会话中预览。' },
  compile: { title: '菜谱录入', icon: 'plus', section: '用户功能', description: '输入菜谱名称、食材和做法，整理为可复用的标准菜谱。' },
  graph: { title: '流程查询', icon: 'graph', section: '用户功能', description: '查询当前菜谱的食材、操作和状态关系。' },
  process: { title: '工艺查询', icon: 'process', section: '用户功能', description: '按工艺阶段阅读标准流程，查询或重建有效工艺。' },
  agent: { title: '智能问答', icon: 'chat', section: '用户功能', description: '用自然语言查询菜谱、标准工艺、设备能力与执行结果。' },
  execution: { title: '执行中心', icon: 'device', section: '用户功能', description: '生成或复用设备执行工艺，核对需要人工确认的步骤。' },
  recipes: { title: '菜谱库', icon: 'book', section: '管理功能', description: '管理已保存菜谱，查看食材、做法和资产复用状态。' },
  reviews: { title: '人工审核', icon: 'check', section: '管理功能', description: '检查待审核内容，修改结构化步骤并恢复保存菜谱和工艺。' },
  'execution-files': { title: '执行文件库', icon: 'folder', section: '管理功能', description: '已保存的设备执行文件；不派发、不模拟。' },
  files: { title: '工艺文件库', icon: 'folder', section: '管理功能', description: '选择菜谱，查看对应的标准工艺和已保存版本。' },
  devices: { title: '设备库', icon: 'device', section: '管理功能', description: '查看系统已经接入的设备适配能力与使用边界。' },
  settings: { title: '系统配置', icon: 'settings', section: '管理功能', description: '检查模型、图谱和本地存储状态，配置修改后请重启后端。' },
  kb: { title: '知识库管理', icon: 'book', section: '管理功能', description: '统一管理原始菜谱、精细化菜谱、标准工艺、设备工艺和图谱状态。' },
};
const userPages = ['replica', 'graph', 'process', 'agent', 'execution'];
const adminPages = ['kb', 'recipes', 'videos', 'files', 'execution-files', 'devices'];
const post = data => ({ method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) });


export function App() {
  const [reviewId, setReviewId] = useState(''), [recipeRefresh, setRecipeRefresh] = useState(0);
  const [page, setPage] = useState(() => pages[location.hash.slice(1)] ? location.hash.slice(1) : 'home');
  const [health, setHealth] = useState(null), [config, setConfig] = useState(null), [devices, setDevices] = useState(null);
  const [recipes, setRecipes] = useState([]), [selected, setSelected] = useState(''), [detail, setDetail] = useState(null);
  const [graph, setGraph] = useState(null), [graphError, setGraphError] = useState(''), [versions, setVersions] = useState([]);
  const [search, setSearch] = useState(''), [device, setDevice] = useState('btbu_robot'), [execution, setExecution] = useState(null);
  const [error, setError] = useState(''), [loading, setLoading] = useState(false), [busy, setBusy] = useState('');
  const [agentText, setAgentText] = useState(''), [messages, setMessages] = useState([]), [agentEvents, setAgentEvents] = useState([]), [agentBusy, setAgentBusy] = useState(false);
  const [form, setForm] = useState({ name: '', ingredients: '', steps: '' }), [compileJob, setCompileJob] = useState(null);
  const [taskCount, setTaskCount] = useState(0), [menuOpen, setMenuOpen] = useState(false);
  const [recentTasks, setRecentTasks] = useState([]);
  const [graphRefresh, setGraphRefresh] = useState(0);
  const sources = useRef(new Set()), selectionRequest = useRef(0), fileInput = useRef(null);
  const current = pages[page], inUser = current.section === '用户功能';
  const userPage={replica:Replication,graph:RecipeToGraph,process:RecipeToProcess,execution:ExecutionCenter}[page]
  const availableRecipes = page === 'replica' ? catalogRecipes(recipes) : workspaceRecipes(recipes);
  useEffect(()=>{
    const excluded = !availableRecipes.some(r=>r.recipe_id===selected) && (page==='replica'
      || (!loading && detail?.recipe_id===selected && (detail.asset_state!=='valid' || detail.deleted)));
    if(userPage && availableRecipes.length && (!selected || excluded)){
      selectRecipe((page==='replica'&&availableRecipes.find(r=>r.recipe_id==='dish_宫保鸡丁')?.recipe_id)||availableRecipes[0].recipe_id)
    }
  },[page,recipes,selected,loading,detail])
  const rawRecipe = detail?.layers?.raw;
  const canonical = detail?.layers?.canonical || (rawRecipe && typeof rawRecipe === 'object' ? {
    ingredients: rawRecipe.recipeIngredient || rawRecipe.ingredients || [],
    steps: { raw: [].concat(rawRecipe.recipeInstructions || rawRecipe.steps || []).map(step => typeof step === 'string' ? { name: step } : step) },
  } : null);
  const selectedName = canonical?.name ? chinese(canonical.name) : recipeName(recipes.find(row => row.recipe_id === selected));

  function go(target) {
    setPage(target); location.hash = target; setMenuOpen(false); setError(''); window.scrollTo({ top: 0 });
  }

  async function refresh() {
    const results = await Promise.allSettled([api('/api/health'), api('/api/config/status'), api('/api/devices'), api('/api/recipes')]);
    const setters = [setHealth, setConfig, setDevices, setRecipes];
    results.forEach((result, i) => {
      if (result.status === 'fulfilled') setters[i](result.value);
      else { if (i === 0) setHealth(null); setError(requestError(result.reason)); }
    });
  }

  useEffect(() => {
    refresh();
    const onHash = () => { const key = location.hash.slice(1); if (pages[key]) setPage(key); };
    window.addEventListener('hashchange', onHash);
    return () => { window.removeEventListener('hashchange', onHash); sources.current.forEach(source => source.close()); };
  }, []);

  async function selectRecipe(id) {
    const request = ++selectionRequest.current;
    setSelected(id); setDetail(null); setGraph(null); setVersions([]); setGraphError(''); setExecution(null); setLoading(true); setError('');
    try {
      const data = await api('/api/recipes/' + encodeURIComponent(id));
      if (request !== selectionRequest.current) return;
      setDetail(data);

    } catch (err) { if (request === selectionRequest.current) setError(requestError(err)); }
    finally { if (request === selectionRequest.current) setLoading(false); }
  }

  async function download(url, title) {
    try {
      const data = await api(url);
      const blobUrl = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8' }));
      const link = document.createElement('a'); link.href = blobUrl; link.download = title + '.json'; link.click();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
    } catch (err) { setError(requestError(err)); }
  }

  function subscribe(id, { onProgress, onComplete, onFailure }) {
    const source = new EventSource('/api/jobs/' + id + '/events'); sources.current.add(source);
    const close = () => { source.close(); sources.current.delete(source); };
    const read = (event, callback) => { try { callback(JSON.parse(event.data)); } catch { close(); onFailure('任务消息未能读取，请刷新资源库检查结果。'); } };
    source.addEventListener('tool', event => read(event, onProgress));
    source.addEventListener('progress', event => read(event, onProgress));
    source.addEventListener('complete', event => read(event, data => { close(); setTaskCount(count => count + 1); setRecentTasks(rows => [{ id, result: data.result, receivedAt: new Date().toISOString() }, ...rows].slice(0, 5)); onComplete(data.result); refresh(); }));
    source.addEventListener('error', event => {
      close();
      if (event.data) read(event, data => onFailure(chinese(data.message, '任务未能完成，请检查服务和配置。')));
      else onFailure('进度连接中断，请刷新资源库检查任务结果，避免重复提交。');
    });
  }

  async function ask(suggestion) {
    const text = (suggestion ?? agentText).trim(); if (!text || agentBusy) return;
    setAgentText(''); setAgentBusy(true); setAgentEvents([]); setError('');
    setMessages(items => [...items, { role: 'user', text }]);
    try {
      const message = selected ? `当前菜谱：${selected} 。用户需求：${text}` : text;
      const { job_id } = await api('/api/agent/jobs', post({ message }));
      subscribe(job_id, {
        onProgress: data => {
          let name = data.message;
          if (data.stage === 'tool_result') { try { name = JSON.parse(data.message).tool; } catch { name = ''; } }
          setAgentEvents(events => [...events, { stage: data.stage, name: toolNames[name] || chinese(name, '正在处理业务需求') }]);
        },
        onComplete: result => { setMessages(items => [...items, { role: 'assistant', data: result }]); setAgentBusy(false); },
        onFailure: message => { setMessages(items => [...items, { role: 'assistant', error: message }]); setAgentBusy(false); },
      });
    } catch (err) { setError(requestError(err)); setAgentBusy(false); }
  }

  async function compile() {
    if (!form.name.trim() || !form.ingredients.trim() || !form.steps.trim()) { setError('请填写菜谱名称、食材和做法。'); return; }
    if (busy) return;
    setBusy('compile'); setError(''); setCompileJob({ status: 'running', stage: 'adapt' });
    const raw = { name: form.name.trim(), ingredients: form.ingredients.split(/\r?\n/).map(x => x.trim()).filter(Boolean), steps: form.steps.split(/\r?\n/).map(x => x.trim()).filter(Boolean) };
    try {
      const { job_id } = await api('/api/jobs', post({ raw_content: raw, input_type: 'structured_json' }));
      subscribe(job_id, {
        onProgress: data => setCompileJob({ status: 'running', stage: data.stage, progress: data.progress }),
        onComplete: result => { setCompileJob(result); setBusy(''); setRecipeRefresh(x => x + 1); refresh(); if (result.recipe_id) selectRecipe(result.recipe_id); },
        onFailure: message => { setCompileJob({ status: 'failed', message }); setBusy(''); },
      });
    } catch (err) { setError(requestError(err)); setBusy(''); setCompileJob({ status: 'failed' }); }
  }

  async function importRecipe(event) {
    const file = event.target.files?.[0]; if (!file) return;
    try {
      const data = JSON.parse(await file.text());
      if (typeof data.name !== 'string' || !Array.isArray(data.ingredients) || !Array.isArray(data.steps)) throw new Error('文件需要包含菜谱名称、食材列表和步骤列表。');
      if (![...data.ingredients, ...data.steps].every(x => typeof x === 'string')) throw new Error('食材和步骤需要逐项填写文字。');
      setForm({ name: data.name, ingredients: data.ingredients.join('\n'), steps: data.steps.join('\n') }); setError('');
    } catch { setError('菜谱文件格式不正确，请改用下方表单填写名称、食材和步骤。'); }
    event.target.value = '';
  }

  async function buildExecution() {
    if (!selected || busy) return; setBusy('execution'); setError('');
    const request = selectionRequest.current, selectedDevice = device;
    try {
      const data = await api('/api/recipes/' + encodeURIComponent(selected) + '/assets');
      const version = data.versions.filter(v => v.kind === 'artifact' && v.status === 'valid' && v.natural_keys?.device_id === selectedDevice).sort((a, b) => b.revision - a.revision)[0];
      if (!version) throw new Error('该设备暂无有效执行资产，请到工艺查询或执行中心生成有效执行文件。');
      const asset = await api(version.url);
      if (request === selectionRequest.current) setExecution({ status: 'valid', artifact: asset.payload, device_id: selectedDevice, dispatched: false, url: version.url, reason: '读取已保存的设备执行工艺，未生成新资产，未下发指令。' });
    }
    catch (err) { setError(requestError(err)); }
    finally { setBusy(''); }
  }

  async function ensureProcess() {
    if (!selected || busy) return; setBusy('process'); setError('');
    try {
      const result = await api('/api/recipes/' + encodeURIComponent(selected) + '/process');
      if (result?.root_function) { await selectRecipe(selected); }
      else setError(chinese(result?.message, '尚未取得有效标准工艺，请检查菜谱状态。'));
    } catch (err) { setError(requestError(err)); }
    finally { setBusy(''); }
  }

  function updateGraph() { setGraphRefresh(value => value + 1); }

  async function loadVersions() {
    if (!selected || busy) return; setBusy('versions'); setError('');
    try {
      const result = await api('/api/recipes/' + encodeURIComponent(selected) + '/assets');
      setVersions(result?.versions || []);
      if (!result?.versions?.length) setError('暂未取得资产版本记录，请检查任务结果或稍后重试。');
    } catch (err) { setError(requestError(err)); }
    finally { setBusy(''); }
  }

  const selectAndGo = id => { selectRecipe(id); go('recipes'); };
  const openReview = id => { setReviewId(id); go('reviews'); };
  const recipeChanged = async () => { setRecipeRefresh(x => x + 1); await refresh(); if (selected) await selectRecipe(selected); };
  const recipePicker = <div className="recipe-selector"><label htmlFor="current-recipe">当前菜谱</label><select id="current-recipe" value={selected} onChange={event => { if (event.target.value) selectRecipe(event.target.value); }}><option value="">请选择一份已有菜谱</option>{workspaceRecipes(recipes).map(row => <option key={row.recipe_id} value={row.recipe_id}>{recipeName(row)}</option>)}</select><button className="button secondary small" onClick={refresh} aria-label="刷新菜谱列表"><Icon name="refresh" size={16}/>刷新</button></div>;
  const needsRecipe = children => !selected ? <Empty action={<button className="button primary" onClick={() => go('recipes')}>前往菜谱库</button>}/> : loading ? <Empty title="正在读取菜谱" text="正在获取真实菜谱、标准工艺与图谱信息，请稍候。"/> : detail ? children : <Empty title="菜谱暂时无法读取" text="请检查服务状态，或重新选择一份菜谱。"/>;
  const processContent = needsRecipe(<><div className="result-strip"><strong>{selectedName}</strong><Badge value={detail?.status}/><Button variant="secondary small" disabled={Boolean(busy)} onClick={ensureProcess}>{busy === 'process' ? '正在查询工艺…' : '查询标准工艺'}</Button>{detail?.layers?.process && <Button variant="secondary small" icon="download" onClick={() => download('/api/recipes/' + encodeURIComponent(selected) + '/process', selectedName + '标准工艺')}>下载工艺文件</Button>}<Button variant="secondary small" onClick={() => go('execution')}>前往执行中心</Button></div>{detail?.layers?.process ? <><StepLayers data={detail.layers.process}/><details className="section-space"><summary>通用标准工艺树视图</summary><ProcessTree node={detail.layers.process.root_function}/></details>{detail?.layers?.process && <details className="section-space"><summary>关联工艺图谱</summary><LayeredRecipeGraph key={selected + ":" + graphRefresh} recipeId={selected}/></details>}</> : <p className="muted">暂未保存标准工艺，请点击“查询标准工艺”。</p>}<SavedDeviceProcesses key={selected} recipeId={selected} devices={devices} onDownload={download}/></>);

  return <div className={`app-shell ${page === 'home' ? 'home-shell' : `workspace-shell ${inUser ? 'user-workspace user-area-page' : 'admin-workspace admin-area-page'}`} `}>
    <header className="topbar"><button className="brand" onClick={() => go('home')} aria-label="返回系统首页"><span className="brand-mark"><Icon name="chef" size={22}/></span><span><strong>智能烹饪专家系统</strong><small>{page === 'home' ? '烹饪专家工作平台' : current.section}</small></span></button><div className="header-context"><span className={`status-dot ${health ? 'online' : ''}`}/>{health ? '本地服务已连接' : '正在检查服务'}{selected && <><i/><span>当前菜谱</span><strong>{selectedName}</strong></>}</div><div className="user-pill"><span>{inUser ? '用' : '管'}</span>{page === 'home' ? '本地环境 · 未连接设备' : inUser ? '用户模式' : '管理员'}</div>{page !== 'home' && <button className="menu-button" onClick={() => setMenuOpen(v => !v)} aria-expanded={menuOpen} aria-label="展开或收起导航">导航</button>}</header>
    {page !== 'home' && <aside className={`sidebar ${menuOpen ? 'open' : ''}`} aria-label="工作区导航"><button className="back-home" onClick={() => go('home')}><Icon name="back" size={16}/>返回首页</button><div className="side-caption">{current.section}</div><nav>{(inUser ? userPages : adminPages).map(key => <button key={key} className={`nav-item ${page === key ? 'active' : ''}`} onClick={() => go(key)} aria-current={page === key ? 'page' : undefined}><Icon name={pages[key].icon} size={19}/><span>{pages[key].title}</span></button>)}</nav><button className="switch-area" onClick={() => go(inUser ? 'recipes' : 'replica')}><Icon name={inUser ? 'folder' : 'chef'} size={18}/>{inUser ? '进入资源管理' : '进入用户工作区'}<Icon name="arrow" size={16}/></button><div className="sidebar-bottom"><div className="side-caption">扩展管理</div><button className="aux-nav" onClick={() => go('compile')}>菜谱录入</button><button className="aux-nav" onClick={() => go('reviews')}>人工审核</button><button className="aux-nav" onClick={() => go('settings')}>系统配置</button><p><span className={`status-dot ${health ? 'online' : ''}`}/><span>本地服务</span><b>{health ? '已连接' : '未连接'}</b></p><p><span className={`status-dot ${config?.llm?.mode === 'llm' ? 'online' : ''}`}/><span>智能问答</span><b>{label(config?.llm?.mode, '检查中')}</b></p><p><span className="status-dot"/><span>真实设备</span><b>未连接</b></p><small>本地存储 · 工艺可追溯</small></div></aside>}
    <main className="main-content">
      {error && <div className="notice danger error-banner" role="alert"><span>{error}</span><button onClick={() => setError('')} aria-label="关闭错误提示">关闭</button></div>}
      {page === 'home' ? <LegacyHome recipes={managedRecipes(recipes)} devices={devices} health={health} config={config} recentTasks={recentTasks} go={go} refresh={refresh}/> : <>
        {userPage ? <div className="v13-user">
          {React.createElement(userPage,{key:page==="execution"?page:page+selected,selected,selectRecipe,recipes:availableRecipes,devices,detail,device,setDevice,go,refresh,download,openReview,execution,setExecution})}
        </div> : <><Breadcrumb items={[{label:'首页',onClick:()=>go('home')},{label:current.section},{label:current.title}]}/>
        <div className="page-heading"><div><span className="section-kicker">{current.section}</span><h1>{current.title}</h1><p>{current.description}</p></div>{page === 'agent' && <Badge value={config?.llm?.mode}/>}</div>
        {inUser && <div className="workflow-nav">{[{ page: 'replica', name: '烹饪大师复刻', icon: 'video' }, { page: 'graph', name: '流程查询', icon: 'graph' }, { page: 'process', name: '工艺查询', icon: 'process' }, { page: 'execution', name: '执行中心', icon: 'device' }].map((step, i) => <button key={step.page} className={page === step.page ? 'active' : ''} onClick={() => go(step.page)}><Icon name={step.icon}/><span>{step.name}</span><small>{String(i + 1).padStart(2, '0')}</small></button>)}</div>}</>}
        {page === 'compile' && <div className="two-column"><Card title="录入菜谱" description="食材和步骤各写一行，无需填写程序字段。" actions={<><input type="file" accept=".json,application/json" ref={fileInput} onChange={importRecipe} hidden/><button className="button secondary small" onClick={() => fileInput.current?.click()}>导入菜谱文件</button></>}><div className="recipe-form"><label>菜谱名称<input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="例如：番茄炒蛋"/></label><label>食材与用量<textarea value={form.ingredients} onChange={e => setForm({ ...form, ingredients: e.target.value })} placeholder={'每行一种食材，例如：\n番茄 200克\n鸡蛋 2个\n食用油 15毫升'}/></label><label>烹饪步骤<textarea className="steps-input" value={form.steps} onChange={e => setForm({ ...form, steps: e.target.value })} placeholder="按顺序描述做法，每行一个步骤，尽量写明时间和温度。"/></label><div className="form-actions"><span>编译需要可用的模型服务</span><button className="button primary" disabled={Boolean(busy)} onClick={compile}>{busy === 'compile' ? '正在编译…' : '开始整理菜谱'}<Icon name="arrow" size={16}/></button></div></div></Card><div className="side-cards"><Card title="任务进度" description="编译结果经过校验后再保存。">{compileJob ? <><div className="result-strip"><Badge value={compileJob.status}/>{compileJob.stage && <span>{label(compileJob.stage)}</span>}</div>{compileJob.progress != null && <progress max="1" value={compileJob.progress} aria-label="菜谱编译进度"/>}{compileJob.status === 'pending_review' && <div className="notice warning">菜谱需要人工审核，不能继续自动生成。</div>}{compileJob.status === 'failed' && <div className="notice danger">{chinese(compileJob.message, '编译失败，请检查模型配置和菜谱内容。')}</div>}{compileJob.recipe_id && <button className="button secondary" onClick={() => selectAndGo(compileJob.recipe_id)}>查看保存的菜谱</button>}</> : <Empty title="等待录入菜谱" text="任务开始后，会在这里展示整理与校验进度。"/>}</Card><Card title="填写小提示"><ul className="tips"><li>尽量补充食材用量、操作时长和火候。</li><li>每个步骤描述一个清楚的操作。</li><li>需要审核时，系统会停止自动生成。</li><li>整理后的菜谱可以在菜谱库中复用。</li></ul></Card></div></div>}
        {page === 'compile' && <><Outcome result={compileJob?.status === 'running' ? null : compileJob} onSelect={selectAndGo} onReview={openReview}/>{compileJob && <Progress value={compileJob.progress == null ? undefined : compileJob.progress * 100} title={label(compileJob.stage, label(compileJob.status))}/>}{compileJob && compileJob.status !== 'running' && <StepLayers data={compileJob.recipe_id === detail?.recipe_id ? detail?.layers?.process : null}/>}<RecipeImportPanel onChanged={recipeChanged} onSelect={selectAndGo} onReview={openReview}/></>}
        {page==='agent' && <InterfacePlaceholder kind={page} go={go}/>}
        {page === 'recipes' && <>{!selected ? <RecipeLibrary onSelect={selectRecipe} onCreate={() => go('compile')} refreshToken={recipeRefresh}/> : <><Button variant="secondary" icon="back" onClick={() => { setSelected(''); setDetail(null); }}>返回菜谱库</Button>{loading ? <Empty title="正在查询菜谱"/> : <RecipeDetail key={selected} detail={detail} onChanged={recipeChanged} onReview={openReview} onSelect={selectAndGo} onDownload={download}/>}</>}</>}
        {page === 'reviews' && <ReviewQueue reviewId={reviewId} onCompleted={id => { setRecipeRefresh(x => x + 1); refresh(); selectAndGo(id); }}/>}
        {page === 'execution-files' && <ExecutionFileLibrary recipes={managedRecipes(recipes)} devices={devices} onRecipe={selectAndGo}/>}
        {page === 'files' && <ProcessLibrary recipes={managedRecipes(recipes)} devices={devices} onRecipe={selectAndGo}/>}
        {page === 'videos' && <VideoLibrary recipes={managedRecipes(recipes)} onRecipe={selectAndGo}/>}
        {page === 'devices' && <DeviceLibrary devices={devices} onExecution={id => { setDevice(id); setExecution(null); go('execution'); }}/>}
        {page === 'kb' && <KnowledgeBase devices={devices} onNavigate={go}/>}
        {page === 'settings' && <div className="settings-grid"><Card title="大模型服务" actions={<Badge value={config?.llm?.mode}/>}><p>{config?.llm?.llm_configured ? '已检测到模型配置。请发起实际对话，确认模型和工具调用是否可用。' : '尚未检测到完整模型配置。当前只能使用有限的规则演示功能。'}</p><div className="setting-note">模型名称、接口地址和任务路由填写在模型配置文件中；访问密钥填写在项目根目录的本地密钥文件中。</div><button className="button secondary" onClick={() => go('agent')}>前往智能问答<Icon name="arrow" size={16}/></button></Card><Card title="知识图谱服务" actions={<Badge tone={config?.neo4j?.configured ? 'neutral' : 'success'}>{config?.neo4j?.configured ? '已填写同步配置' : '离线可用'}</Badge>}><p>本地菜谱图谱可以离线生成和查询。填写远程图谱地址不代表已经连接，也不会自动同步。</p><div className="setting-note">服务器地址、用户名和数据库名填写在图谱配置文件；密码填写在本地密钥文件。</div></Card><Card title="本地数据存储"><div className="device-facts"><p><span>菜谱与工艺</span><strong>本地数据库与文件</strong></p><p><span>版本记录</span><strong>随资产持久保存</strong></p><p><span>任务进度</span><strong>重启服务后清空</strong></p></div><p className="muted">备份前请停止后端，并将运行数据目录下的数据库与资产文件一并备份。</p></Card><Card title="配置与使用帮助"><ul className="tips"><li>详细文件位置与填写示例，请查看项目根目录的操作手册。</li><li>修改模型或图谱配置后，需要重启后端。</li><li>本页只读取状态，不展示或修改访问密钥。</li><li>设备派发、视频识别与遥测尚未开放。</li></ul><button className="button secondary" onClick={refresh}><Icon name="refresh" size={16}/>重新检查状态</button></Card></div>}
      </>}
      <footer className="page-footer">智能烹饪专家系统<span>真实资产 · 本地保存 · 人工确认</span></footer>
    </main>
  </div>;
}

if (typeof document !== 'undefined' && document.getElementById('root')) {
  createRoot(document.getElementById('root')).render(<App/>);
}
