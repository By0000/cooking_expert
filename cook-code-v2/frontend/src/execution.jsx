import React,{useEffect,useState} from 'react'
import {api,postBody} from './api.js'
import {callText} from './presentation.js'
import {Card,Button,SectionTitle,PageHeader,Badge} from './legacy/views.jsx'
import {base,fileText} from './user-data.js'

import {workspaceRecipes} from './catalog.js'

const endpoint='/api/execution-tasks'
const states={prepared:'待准备',waiting_device:'等待设备接入',cancelled:'已取消'}
const kinds={created:'任务已创建',artifact_loaded:'已关联执行文件',artifact_generated:'已生成执行文件',
 warnings_acknowledged:'已确认人工核对',waiting_device_declared:'等待设备接入',cancelled:'任务已取消'}
const time=s=>new Date(s).toLocaleString('zh-CN')
const version=v=>v?v.asset_id+' · v'+v.revision:'暂无匹配文件'
export function ExecutionCenter({selected,selectRecipe,recipes:allRecipes,device,setDevice,devices,execution,detail}){
 const recipes=workspaceRecipes(detail&&!allRecipes.some(r=>r.recipe_id===selected)?[detail,...allRecipes]:allRecipes)
 const [versions,setVersions]=useState([]),[revision,setRevision]=useState(null)
 const [task,setTask]=useState(null),[tasks,list]=useState([]),[body,show]=useState()
 const [checked,check]=useState(false),[tab,setTab]=useState('steps'),[busy,lock]=useState(false),[error,fail]=useState('')
 const adapters=devices?.devices||{}
 const name=id=>recipes.find(r=>r.recipe_id===id)?.name||id||'未选择'
 const valid=versions.filter(v=>v.status==='valid'&&v.natural_keys.recipe_id===selected).sort((a,b)=>b.revision-a.revision)
 const processes=valid.filter(v=>v.kind==='process')
 const proc=processes.find(v=>version(v)===revision)||processes[0]
 const files=valid.filter(v=>v.kind==='artifact'&&v.natural_keys.device_id===device&&proc&&
    v.provenance.inputs.some(i=>i.asset_kind==='process'&&i.asset_id===proc.asset_id&&i.revision===proc.revision))
 const file=files.find(v=>execution?.asset_id===v.asset_id&&execution.artifact_revision===v.revision)||files[0]
 const prepared=task?.status==='prepared', waiting=task?.status==='waiting_device',ref=task?.artifact_ref
 const allowed=!busy&&!!proc&&!!adapters[device]?.adapter_available&&(!task||prepared)
 const review=!task?'—':!ref?'暂无文件':task.requires_review?(task.warnings_acknowledged?'已确认':'待确认'):'无需核对'
 const rows=body?.execution?.calls?.map((line,i)=>({step_id:i+1,instruction:line.startsWith('#')?line:callText(line),
   action:line.match(/^device\.(\w+)/)?.[1]||'说明',executor:adapters[device]?.display_name || '未知设备'}))||body?.cooking_workflow||[]
 const readVersions=id=>api(base(id)+'/assets').then(r=>r.versions)
 useEffect(()=>{
   let live=true
   api(endpoint).then(v=>{if(live)list(v)}).catch(e=>fail(e.message))
   return ()=>{live=false}
 },[])
 useEffect(()=>{
   let live=true
   setVersions([])
   if(selected)readVersions(selected).then(v=>{if(live)setVersions(v)}).catch(e=>fail(e.message))
   return ()=>{live=false}
 },[selected])
 function reset(){setTask(null);show(null);check(false);fail('');setRevision(null);setTab('steps')}
 async function operate(action,id){
   lock(true);fail('');check(false)
   let tid=id||task?.task_id
   try{
     if(!tid){
       const t=await api(endpoint,postBody({recipe_id:selected,device_id:device,process_asset_id:proc.asset_id,process_revision:proc.revision}))
       tid=t.task_id;setTask(t)
     }
     const url=endpoint+'/'+tid
     if(['load','generate'].includes(action)){
       await api(url+'/artifact',postBody(action==='generate'?{generate:true}:{artifact_asset_id:file.asset_id,artifact_revision:file.revision}))
     }else if(action)await api(url+'/'+action,postBody({}))
   }catch(e){fail('任务操作失败。'+e.message)}
   finally{
     try{
       list(await api(endpoint))
       if(tid){
         const t=await api(endpoint+'/'+tid)
         setTask(t);show(null);setDevice(t.device_id)
         setRevision(version({asset_id:t.process_asset_id,revision:t.process_revision}))
         if(selected!==t.recipe_id)await selectRecipe(t.recipe_id)
         setVersions(await readVersions(t.recipe_id))
         if(t.artifact_ref){
           const data=await api('/api/assets/artifact/'+encodeURIComponent(t.artifact_asset_id)+'?revision='+t.artifact_revision)
           show(data.payload.payload)
         }
       }
     }catch(e){fail('刷新任务失败。'+e.message)}
     lock(false)
   }
 }
 return <>
 <PageHeader eyebrow="PROCESS EXECUTION / TASK CENTER" title="执行中心" description="选择菜谱与设备，加载匹配工艺，创建任务并查看执行状态。" action={<Badge tone="warning">本地任务 · 无真实设备通信</Badge>}/>
 <Card className="execution-task-setup">
 <SectionTitle title="任务准备" hint="菜谱 → 设备 → 工艺文件 → 执行任务"/>
 <div className="execution-task-selectors">
 <label>选择菜谱<select disabled={busy} value={selected} onChange={e=>{reset();selectRecipe(e.target.value)}}>{recipes.map(r=><option key={r.recipe_id} value={r.recipe_id}>{r.name}</option>)}</select></label>
 <label>选择设备<select disabled={busy} value={device} onChange={e=>{reset();setDevice(e.target.value)}}>{Object.entries(adapters).map(([id,d])=><option key={id} value={id}>{d.display_name}</option>)}</select></label>
 <label>选择工艺版本<select disabled={busy} value={proc?version(proc):''} onChange={e=>{reset();setRevision(e.target.value)}}>
 {!proc&&<option>暂无有效标准工艺</option>}{processes.map(v=><option key={version(v)}>{version(v)}</option>)}</select></label>
 <div className="execution-task-file-status"><span>匹配工艺文件</span><strong>{version(file)}</strong></div></div>
 <div className="execution-task-buttons">
 <Button disabled={!allowed||!file} variant="secondary" onClick={()=>operate('load')}>加载已有工艺文件</Button>
 <Button disabled={!allowed} variant="secondary" onClick={()=>operate('generate')}>生成工艺文件</Button>
 <Button disabled={!allowed||!!task} onClick={()=>operate()}>创建执行任务</Button>
 <Button disabled={busy} variant="secondary" onClick={reset}>准备新任务</Button></div>
 {!proc&&<p className="execution-task-note">请先在工艺查询生成有效标准工艺。</p>}
 {error&&<p className="execution-task-error" role="alert">{error}</p>}</Card>
 <div className="dispatch-overview">
 <Card className="dispatch-task-card"><SectionTitle title="当前任务" action={<Badge>{states[task?.status]||'未创建'}</Badge>}/>
 <div className="dispatch-task-dish"><span>菜品</span><strong>{name(selected)}</strong></div>
 <p className="execution-task-note">设备：{adapters[device]?.display_name || '未知设备'} · 工艺：{version(proc)} · 执行文件：{version(ref)}</p>
 <p>人工核对：{review} · {task?.events.length||0} 条事件</p>
 <p>{waiting?'等待设备接入，仅记录本地状态，未发送指令。':task?.status==='cancelled'?'已取消':'尚无设备执行步骤'}</p></Card>
 <Card className="dispatch-flow-card"><SectionTitle title="任务关系" hint="已创建任务保存独立快照"/>
 <div className="dispatch-flow"><div><span>01</span><strong>菜谱</strong><small>{detail?.name||name(selected)}</small></div>
 <i>→</i><div><span>02</span><strong>工艺文件</strong><small>{version(ref)}</small></div>
 <i>→</i><div className="active"><span>03</span><strong>设备执行</strong><small>{adapters[device]?.display_name || '未知设备'} · {waiting?'等待设备接入':'未开始'}</small></div></div></Card></div>
 <div className="dispatch-main-grid">
 <Card className="dispatch-steps-card">
 <div className="result-tabs dispatch-tabs"><button className={tab==='steps'?'active':''} onClick={()=>setTab('steps')}>执行步骤</button>
 <button className={tab==='file'?'active':''} onClick={()=>setTab('file')}>执行文件</button><Badge>{ref?'v'+ref.revision:'未加载'}</Badge></div>
 {!body?<div className="empty">请加载工艺文件或选择历史任务。</div>:tab==='file'?<pre className="instruction-code dispatch-instruction-code">{fileText(body)}</pre>:
 <div className="dispatch-steps-table"><div className="dispatch-step-row table-head">{['步骤','操作描述','对应动作','执行设备','状态'].map(x=><span key={x}>{x}</span>)}</div>
 {rows.map(r=><div className="dispatch-step-row" key={r.step_id}><span>{r.step_id}</span><span>{r.instruction}{r.requires_confirmation?' · 需人工确认':''}</span><code>{r.action}</code><span>{r.executor}</span><span className="dispatch-step-status">待设备接入</span></div>)}</div>}
 {!!task?.requires_review&&<><ul className="dispatch-device-warning">{task.warnings.map(w=><li key={w}>{w}</li>)}</ul>
 <label className="execution-warning-ack"><input type="checkbox" disabled={!prepared||!!task.warnings_acknowledged||busy} checked={checked||!!task.warnings_acknowledged} onChange={e=>check(e.target.checked)}/>我已阅读执行文件中的人工核对警告。本操作仅在本地执行，不代表设备适配审核通过。</label>
 <Button disabled={busy||!checked||!prepared||!!task.warnings_acknowledged||!body} onClick={()=>operate('acknowledge')}>{task.warnings_acknowledged?'已确认':'确认人工核对'}</Button></>}
 <div className="dispatch-actions dispatch-steps-actions">
 <Button disabled={busy||!prepared||!body||ref?.status!=='valid'||!!task?.requires_review&&!task.warnings_acknowledged} onClick={()=>operate('wait-for-device')}>等待设备接入</Button>
 <Button variant="danger" disabled={busy||!task||task.status==='cancelled'} onClick={()=>operate('cancel')}>取消任务</Button></div></Card>
 <div className="dispatch-side"><Card className="dispatch-device-card"><SectionTitle title="任务详情" hint="任务状态 · 非设备遥测"/>
 <dl className="execution-task-details">{Object.entries({'任务编号':task?.task_id,'菜谱 ID':task?.recipe_id,'设备 ID':task?.device_id,'工艺 ID':task&&version(proc),'执行文件':ref&&version(ref),'登记能力':adapters[device]?.adapter,'创建时间':task&&time(task.created_at),'人工核对':review}).map(([k,v])=><React.Fragment key={k}><dt>{k}</dt><dd>{v||'—'}</dd></React.Fragment>)}</dl>
 <p className="execution-task-note">仅记录真实动作，不发送真实指令</p></Card>
 <Card><SectionTitle title="执行日志"/><div className="execution-task-logs" aria-live="polite">{task?.events.length?task.events.map(e=><div key={e.event_id}><time>{time(e.created_at)}</time><p>{kinds[e.event_type]}</p><code>{JSON.stringify(e.payload)}</code></div>):'暂无执行日志'}</div></Card></div></div>
 <Card className="execution-task-history"><SectionTitle title="任务记录" hint={tasks.length+' 个任务'}/>
 {!tasks.length?<div className="empty">创建第一个任务后，任务记录将在这里显示。</div>:<div className="execution-task-history-list">{tasks.map(t=><button key={t.task_id} disabled={busy} className={task?.task_id===t.task_id?'selected':''} onClick={()=>operate(null,t.task_id)}>
 <span><strong>{name(t.recipe_id)} · {t.display_name || adapters[t.device_id]?.display_name || '未知设备'}</strong><small>{t.task_id}</small></span>
 <span>{time(t.created_at)} · 工艺 v{t.process_revision}<small>执行文件 {t.artifact_revision||'—'} · {t.events.length} 条事件</small></span><Badge>{states[t.status]}</Badge></button>)}</div>}</Card></>
}
