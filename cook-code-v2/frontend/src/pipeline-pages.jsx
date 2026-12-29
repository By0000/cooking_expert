import React,{useState,useEffect} from 'react'
import {RecipeDisplay,ProcessFileViewer,MideaWorkflowViewer,WorkflowNavigation,GraphViewer,ProgressIndicator} from './legacy/views.jsx'
import {RecipeEntryPanel} from './entry.jsx'
import {Icon} from './components.jsx'
import {LayeredRecipeGraph} from './layered.jsx'
import {StepLayers,SavedDeviceProcesses,OpenFireWorkflowViewer,WarningChecklist} from './process.jsx'
import {workspaceRecipes} from './catalog.js'
import {callText} from './presentation.js'
import {api,postBody} from './api.js'
import {base,fileText,simpleRecipe,refinedRecipe} from './user-data.js'

const GitBranch=p=><Icon name="graph" {...p}/>,FileCode2=p=><Icon name="process" {...p}/>
export const processDeviceType = adapter => ({btbu:'robot',midea:'midea',openfire:'openfire'}[adapter] || 'unknown')
export const legacyProcessNotice = '该菜谱为历史待核验资产，尚无可用标准工艺；请重新上传同名菜谱生成有效版本，或选择有效菜谱后再生成工艺文件。'
function useInput({detail,recipes,selected}){
 const simple=simpleRecipe(detail),refined=refinedRecipe(detail),input=refined||simple
 const [status,setStatus]=useState('idle'),[stage,setStage]=useState(''),[error,fail]=useState('')
 return {simple:simple||{steps:[]},refined,input,recipe:input,status,setStatus,stage,setStage,error,fail,
 recipes:workspaceRecipes(detail&&!recipes.some(r=>r.recipe_id===selected)?[detail,...recipes]:recipes)}
}
export function RecipeToGraph(props){
 const {detail,selected,selectRecipe,go}=props
 const {input,recipe,refined,status,setStatus,stage,setStage,error,fail,recipes}=useInput(props)
 const [graph,setGraph]=useState()
 const dishId=selected,svg=graph?.svg,outputFilename=graph?.source_path||graph?.source
 const nodes=(svg?.match(/<rect class="graph-node/g)||[]).length
 const notice='图谱文件在菜谱上传/编译时已生成并保存；本页读取已保存图谱文件，缺失时自动补生成（不向 Neo4j 写入）。'
 async function generateGraph(){
   setStatus('processing');setStage('检查/生成图谱文件');fail('');setGraph(undefined)
   try{await api(base(selected)+'/graph/generate',postBody({}));setStage('读取分层图谱');setGraph(await api(base(selected)+'/graph/layered'));setStatus('success');setStage('图谱已加载')}
   catch(e){setStatus('error');fail([e.message,JSON.stringify(e.detail?.errors||e.detail?.issues)].join(' '))}
 }
 return <RecipeEntryPanel {...props}>
    {({ openCreate, batchImportButton }) => <div className="user-processing-page page-recipe-to-graph">
    <header className="page-header"><div><div className="eyebrow">PROCESS GRAPH / 02</div><h1>流程查询</h1><p>展示已保存的图谱文件，缺失时补生成，并渲染分层 SVG 图谱。</p></div></header>
    <div className="processing-layout processing-layout-graph">
      <section className="card processing-control-panel r2g-input-card">
        <div className="processing-section-heading"><div><span>INPUT RECIPE</span><h2>选择菜谱</h2></div><GitBranch size={19} /></div>
        <div className="r2g-input-grid">
          <div className="r2g-input-left">
            <label className="processing-select-label">菜谱<select disabled={status==='processing'} value={selected} onChange={event => selectRecipe(event.target.value)}><option value="">请选择菜谱</option>{recipes.map(item => <option key={item.recipe_id} value={item.recipe_id}>{item.name}</option>)}</select></label>
            <div className="processing-inline-actions"><button type="button" className="btn secondary" onClick={openCreate}>上传 / 新建菜谱</button>{batchImportButton}</div>
            {notice && <p className="workspace-note" role="status">{notice}</p>}
            {recipe ? <div className="processing-recipe-summary"><strong>{recipe.name}</strong><span>{recipe.category}</span><span>食材 {input.ingredients.length} 项 · 步骤 {input.steps.length} 步</span><b className={refined ? 'ready' : 'warning'}>{refined ? '已精细化' : '使用标准步骤'}</b></div> : <p className="workspace-note">请选择一个菜谱开始。</p>}
            <button type="button" className="btn primary processing-primary-action" onClick={generateGraph} disabled={!recipe || status === 'processing'}><GitBranch size={16} />{status === 'processing' ? '正在生成…' : '生成流程图'}</button>
            <ProgressIndicator status={status} currentStage={stage} error={error} />
          </div>
          <div className="r2g-input-right">
            {recipe ? <>{input.rawText&&<details><summary>原始菜谱</summary><pre>{input.rawText}</pre></details>}<RecipeDisplay recipe={input} title="菜谱输入" subtitle="将提交到图谱流水线" collapsible /></> : <div className="r2g-recipe-empty"><RecipeDisplay recipe={{name:"暂无菜谱",ingredients:[],steps:[]}} title="菜谱输入" collapsible/></div>}
          </div>
        </div>
      </section>
      {graph?<LayeredRecipeGraph recipeId={selected} initial={graph} Viewer={GraphViewer}/>:<GraphViewer dishName={detail?.name}/>}
    </div>
    {graph !== undefined && <section className="card processing-output-summary"><div className="processing-section-heading"><div><span>PIPELINE OUTPUT</span><h2>图谱生成结果</h2></div><small>{outputFilename}</small></div><div className="processing-metrics"><span>节点 {nodes} · L0–L4 · 本地资产，未导入 Neo4j</span><span>图谱 ID <b>{dishId || '—'}</b></span><span>图谱文件 <b>{graph.graph_asset ? `已保存 · 第 ${graph.graph_asset.revision} 版 · ${graph.graph_asset.asset_id}` : graph.source === 'legacy' ? '历史图谱' : '未保存（临时导出）'}</b></span><span>输出文件 <b>{outputFilename || '—'}</b></span><span>SVG 状态 <b>{svg ? '已加载' : '暂无'}</b></span></div></section>}
    <WorkflowNavigation label="下一步：生成工艺文件" onNext={() => recipe && go('process')} disabled={!recipe} />
    </div>}
  </RecipeEntryPanel>
}

export function RecipeToProcess(props){
 const {detail,selected,selectRecipe,go,device:selectedDeviceId,setDevice:setSelectedDeviceId,setExecution}=props
 const {simple,input,recipe,refined,status,setStatus,stage,setStage,error,fail,recipes}=useInput(props)
 const devices=Object.entries(props.devices?.devices||{}).filter(([,v])=>v.adapter_available).map(([id,v])=>({id,name:v.display_name,deviceType:processDeviceType(v.adapter)}))
 const device=devices.find(d=>d.id===selectedDeviceId)
 const [result,setProcess]=useState(),[standard,setStandard]=useState(),[notice,setNotice]=useState('')
 useEffect(()=>{if(detail?.layers.process)api(base(selected)+'/process').then(setStandard).catch(e=>fail(e.message))},[detail])
 async function generateProcess(){
   setStatus('processing');fail('');setNotice('');setProcess();setExecution(null)
   try{
    if(!detail.layers.process||detail.freshness==='stale'){
      setStage('生成标准工艺')
      const created=await api(base(selected)+'/process',postBody({}))
      if(created.status==='legacy'){setNotice(legacyProcessNotice);setStatus('idle');setStage('历史菜谱待核验');return}
      if(!['HIT','MISS'].includes(created.status))throw Error(created.message||'请先更新标准工艺')
    }
    setStage('生成设备工艺');setStandard(await api(base(selected)+'/process'))
    const r=await api(base(selected)+'/execution',postBody({device_id:selectedDeviceId}))
    setProcess(r);setExecution(r);setStatus('success');setStage(r.status==='HIT'?'已复用执行文件':'已生成执行文件')
   }catch(e){setStatus('error');fail((e.status===409?'请先生成或更新标准工艺。':'生成工艺失败。')+e.message)}
 }
 const body=result?.artifact.payload,calls=body?.execution?.calls||[]
 const viewerSteps=calls.map((call,id)=>({id,name:call.startsWith('#')?call:callText(call),actions:[call]}))
 const issues=[...(body?.execution?.warnings||body?.warnings||[]),...(body?.audit?.anomalies||[]).map(a=>a.detail||JSON.stringify(a))]
 const process=result&&device&&{deviceType:device.deviceType,version:'v'+result.artifact_revision,commands:calls,workflowSteps:body.cooking_workflow,steps:body.cooking_workflow||calls,status:result.requires_review?'需核对':'已保存'}
 function download(){
   const a=document.createElement('a')
   a.href=URL.createObjectURL(new Blob([fileText(body)],{type:body.execution?'text/plain':'application/json'}))
   a.download=recipe.name+(body.execution?'.txt':'.json');a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 }
  return <div className="user-processing-page page-recipe-to-process">
    <header className="page-header"><div><div className="eyebrow">PROCESS FILE / 03</div><h1>工艺查询</h1><p>将精细化菜谱转化为设备候选动作、执行步骤和可下载的工艺文件。</p></div></header>
    <div className="processing-layout processing-layout-process">
      <section className="card processing-control-panel r2p-input-card">
        <div className="processing-section-heading"><div><span>INPUT RECIPE</span><h2>选择菜谱和设备</h2></div><FileCode2 size={19} /></div>
        <div className="r2p-input-grid">
          <div className="r2p-input-left">
            <label className="processing-select-label">菜谱<select disabled={status==='processing'} value={selected} onChange={event => selectRecipe(event.target.value)}><option value="">请选择菜谱</option>{recipes.map(item => <option key={item.recipe_id} value={item.recipe_id}>{item.name}</option>)}</select></label>
            <label className="processing-select-label">设备<select disabled={status==='processing'} value={selectedDeviceId} onChange={event => { setSelectedDeviceId(event.target.value); setProcess(undefined);setExecution(null);setStatus("idle");fail("");setNotice(''); }}><option value="">请选择设备</option>{devices.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
            {recipe ? <div className="processing-recipe-summary"><strong>{recipe.name}</strong><span>精细化步骤 {(refined?.steps.length||0)} 步 · 标准步骤 {simple.steps.length} 步</span><b className={device ? 'ready' : 'warning'}>{device ? `设备：${device.name}` : '请选择设备'}</b></div> : <p className="workspace-note">请选择一个菜谱开始。</p>}
            <button type="button" className="btn primary processing-primary-action" onClick={generateProcess} disabled={!recipe || !device || status === 'processing'}><FileCode2 size={16} />{status === 'processing' ? '正在生成…' : '生成工艺文件'}</button>
            <ProgressIndicator status={status} currentStage={stage} error={error} />
            {(notice || detail?.asset_state==='legacy') && <p className="notice info" role="status">{notice || legacyProcessNotice}</p>}
          </div>
          <div className="r2p-input-right">
            {recipe ? <RecipeDisplay recipe={input} title="工艺输入" subtitle="候选动作将基于这些步骤生成" collapsible /> : <div className="r2p-recipe-empty"><RecipeDisplay recipe={{name:"暂无菜谱",ingredients:[],steps:[]}} title="工艺输入" collapsible/></div>}
          </div>
        </div>
      </section>
      {process ? <ProcessResultViewer type={process.deviceType} body={body} title={`${recipe?.name ?? '菜谱'} · ${device.name} · ${process.version}`} viewerSteps={viewerSteps} warnings={issues} onDownload={download}/> : <section className="card processing-empty-large"><FileCode2 size={35} /><strong>选择菜谱和设备并生成工艺文件</strong><span>候选动作和人工核对项会在这里显示。</span></section>}
    </div>
    {process && <section className="card processing-output-summary"><div className="processing-section-heading"><div><span>PROCESS STATUS</span><h2>工艺文件已保存</h2></div><small>{result?.status} · {result?.asset_id}</small></div><div className="processing-metrics"><span>版本 <b>{process.version}</b></span><span>步骤 <b>{process.steps.length}</b></span><span>状态 <b>{process.pipelineStatus ?? process.status}</b></span></div></section>}
    {result&&<section className="workspace-note">设备指令未下发 · {result.requires_review?'需人工核对':'无需人工核对'} · {result.status==='HIT'?'复用':'新生成'}
      {body.audit&&<details><summary>审计 {body.audit.verdict} · 折算 {body.audit.changes.length} · 跳过 {body.audit.skipped.length}</summary><pre>{JSON.stringify(body.audit,null,2)}</pre></details>}</section>}
    <details><summary>标准工艺流程 · {standard?.metadata?.generation_mode||'暂无生成信息'}</summary>
      <pre>{JSON.stringify(standard?.metadata?.llm,null,2)}</pre><StepLayers data={standard||detail?.layers.process||{}}/></details>
    {selected&&<details><summary>已保存设备执行资产</summary><SavedDeviceProcesses key={result?.artifact_revision+selectedDeviceId} recipeId={selected} devices={props.devices} onDownload={props.download}/></details>}
    <WorkflowNavigation label="下一步：进入执行中心" onNext={() => go('execution')} disabled={!process || process.status === 'failed' || !process?.steps.length} />
  </div>;
}

export function ProcessResultViewer({type,body,title,viewerSteps=[],warnings=[],onDownload}){
 if(type==='robot')return <ProcessFileViewer title={title} content={(body?.execution?.calls||[]).join('\n')} steps={viewerSteps} warnings={warnings} onDownload={onDownload}/>
 if(type==='midea')return <MideaWorkflowViewer title={title} steps={body?.cooking_workflow||[]} warnings={warnings} onDownload={onDownload}/>
 if(type==='openfire')return <section><WarningChecklist warnings={warnings}/><OpenFireWorkflowViewer body={body} title={title} downloadSlot={<button className="btn secondary" onClick={onDownload}>下载工艺文件</button>}/></section>
 return <section className="notice info">未识别的设备适配器，请查看原文并人工核对。<button onClick={onDownload}>下载工艺文件</button></section>
}
