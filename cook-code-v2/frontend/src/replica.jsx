import React,{useState,useEffect,useRef} from 'react'
import {Card,PageHeader,SectionTitle,Button,Badge,ResultComparison,WorkflowNavigation,VideoPlayer} from './legacy/views.jsx'
import {Icon} from './components.jsx'
import {simpleRecipe,refinedRecipe,ingredient as recipeIngredientText,base} from './user-data.js'
import {api,runJob} from './api.js'
import chicken from './assets/kung-pao-chicken.png'
import eggs from './assets/tomato-eggs.png'
const recipeMedia={
 dish_宫保鸡丁:{image:chicken,video:'/videos/kung-pao-chicken.mp4'},
 dish_西红柿炒鸡蛋:{image:eggs,video:'/videos/tomato-eggs.mp4'}
}
const Play=({size})=><svg width={size} height={size} viewBox="0 0 16 16"><path fill="currentColor" d="M3 1L15 8 3 15Z"/></svg>
const Pause=({size})=><svg width={size} height={size} viewBox="0 0 16 16"><path fill="currentColor" d="M3 2h4v12H3zM9 2h4v12H9z"/></svg>
const Upload=p=><Icon {...p} name="upload"/>, Maximize2=p=><Icon {...p} name="expand"/>, FileVideo2=p=><Icon {...p} name="video"/>
const formatMediaTime=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
export function Replication({recipes:cases,selected,detail,selectRecipe,go,refresh}){
 const [expanded,setExpanded]=useState(false),[videoExpanded,setVideoExpanded]=useState(false)
 const [mediaDuration,setMediaDuration]=useState(''),[mediaError,setMediaError]=useState(false),[localVideo,setVideo]=useState()
 const [paused,setPaused]=useState(false),[tab,setTab]=useState('rough'),resultRef=useRef()
 const [stage,setStage]=useState(''),[saveNotice,notice]=useState(''),[snapshot,setSnapshot]=useState()
 const [refinementError,fail]=useState(''),[replicationBusy,busy]=useState(false)
 const media=recipeMedia[selected]||{},videoSource=localVideo?.url||media.video
 useEffect(()=>()=>{if(localVideo)URL.revokeObjectURL(localVideo.url)},[localVideo])
 const controller=useRef()
 useEffect(()=>{controller.current=new AbortController();return ()=>controller.current.abort()},[])
 async function loadSnapshot(){
   try{setSnapshot(await api(base(selected)+'/refined',{signal:controller.current.signal}))}
   catch(e){if(e.status!==404&&e.name!=='AbortError')fail(e.message)}
 }
 useEffect(()=>{if(detail?.refined_snapshot)loadSnapshot()},[detail?.refined_snapshot?.revision])
 function loadLocalVideo(file){
   if(file){setMediaError(false);setMediaDuration('');setVideo({name:file.name,url:URL.createObjectURL(file)})}
 }
 async function requestFullscreen(){
   try{await resultRef.current.requestFullscreen()}catch{setExpanded(true)}
 }
 async function runReplication(){
   busy(true);fail('');notice('');setStage('正在提交')
   try{
     const result=await runJob({raw_content:detail.layers.raw},{path:base(selected)+'/refine',signal:controller.current.signal,
       onProgress:e=>setStage(s=>s+' → '+(e.event==='refined_saved'?'精细化已自动保存 v'+e.refined_revision:e.stage))})
     if(result.status==='pending_review')fail('已进入人工审核队列 · '+result.review_id)
     else if(['HIT','MISS'].includes(result.status)){
       notice('精细化已自动保存并生成图谱');await selectRecipe(selected);await refresh()
     }else fail(result.failure?.error_message||'精细化任务未成功，请检查审核记录')
   }catch(e){if(e.name!=='AbortError')fail(e.message)}
   finally{await loadSnapshot();setTab('refined');busy(false)}
 }
 const simple=simpleRecipe(detail),refinedResult=refinedRecipe(snapshot?{...detail,layers:{refined:snapshot.refined}}:detail)
 const standardSteps=simple?.steps||[],refinedSteps=refinedResult?.steps||[],outputIngredients=refinedResult?.ingredients||[]
 const refineRows=refinedSteps.map((refined,index)=>({index,refined,original:standardSteps[index],changed:!!standardSteps[index]&&standardSteps[index]!==refined}))
 const changedCount=refineRows.filter(r=>r.changed).length,processorOutput=refinedResult
 const caseName=detail?.name||'',recipeName=caseName,data={category:simple?.category,video:media.video?.split('/').pop(),standardized:{ingredients:simple?.items}}
 const renderRecipeResult = (modal = false) => paused ? <div className="replica-paused"><Pause size={42}/><strong>结果展示已暂停</strong><span>点击“继续”恢复标准化与精细化内容</span></div> : <>
    <div className="result-tabs replica-tabs"><button className={tab==='rough'?'active':''} onClick={()=>setTab('rough')}>简单菜谱</button><button className={tab==='refined'?'active':''} onClick={()=>setTab('refined')}>精细化菜谱</button><Badge tone="blue">本地样本</Badge></div>
    {tab==='rough'?<div className="replica-result-grid">
      <aside className="replica-recipe-index">
        <span className="column-index">01 / SIMPLE RECIPE OUTPUT</span>
        <h3>{recipeName}</h3>
        <p>{data.category}</p>
        <div className="replica-facts"><span>食材<strong>{data.standardized.ingredients?.length ?? 0}</strong></span><span>步骤<strong>{standardSteps.length}</strong></span><span>时间戳<strong>未提供</strong></span></div>
        <h4>简单菜谱食材</h4>
        <div className="replica-ingredient-chips">{(data.standardized.ingredients??[]).map((item,index)=><span key={`${item.name??item}-${index}`}>{recipeIngredientText(item)}{typeof item!=='string'&&item.category&&<small>{item.category === 'seasoning' ? '调味料' : '食材'}</small>}</span>)}</div>
      </aside>
      <div className="replica-step-column">{simple?.rawText&&<details><summary>原始菜谱</summary><pre>{simple.rawText}</pre></details>}{!standardSteps.length&&<p>暂无简单菜谱步骤</p>}
        <div className="recipe-status"><span>菜谱内容：<b>菜名、食材与步骤</b></span><span>步骤时间：<b>源数据未标注</b></span></div>
        <div className={`recipe-steps ${modal?'modal-steps':''}`}>{standardSteps.map((step,i)=><article key={`rough-${i}`} className="recipe-step recipe-step-static"><div className="step-number">{String(i+1).padStart(2,'0')}</div><div><strong>烹饪步骤 {i + 1}</strong><span>视频时间 --:-- · 源数据未标注</span><p>{step}</p></div></article>)}</div>
      </div>
    </div>:!refinedResult?<p className="workspace-note">该菜谱暂无精细化层，可点击生成精细化菜谱</p>:<div className="recipe-service-output">
      <div className="service-output-head"><div><span>REFINED RECIPE / SERVICE</span><h3>精细化菜谱</h3><p>精细化菜谱产物</p></div><Badge tone="blue">已保存</Badge></div>
      <div className="service-output-metrics"><div><span>烹饪步骤</span><strong>{refinedSteps.length}</strong></div><div><span>食材数量</span><strong>{outputIngredients.length}</strong></div><div><span>更新步骤</span><strong>{changedCount}</strong></div></div>
      <div className="service-output-grid">
        <aside className="output-recipe-fields">
          <div className="output-field"><span>菜谱名称</span><strong>{processorOutput.name}</strong></div>
          <div className="output-field"><span>食材与用量</span><ol>{outputIngredients.map((ingredient,index)=><li key={`${ingredient}-${index}`}>{ingredient}</li>)}</ol></div>
        </aside>
        <section className="output-step-field">
          <div className="output-field-title"><div><span>精细化烹饪步骤</span></div><small>已自动保存</small></div>
          <div className={`refined-output-steps ${modal?'modal-steps':''}`}>{refineRows.map(row=><article key={`refined-${row.index}`} className="refined-output-step refined-output-step-static"><div className="refined-step-head"><span>步骤 {row.index + 1}</span><b className={row.changed?'processed':'retained'}>{!row.original?'无原步骤':row.changed?'已细化':'保留原步骤'}</b></div><p>{row.refined}</p>{row.changed&&<div className="original-step"><span>简单菜谱原步骤</span><del>{row.original}</del></div>}</article>)}</div>
        </section>
      </div>
    </div>}
  </>;

  return <>
    <PageHeader eyebrow="VIDEO REPLICATION / 01" title="烹饪大师复刻" description="选择真实样本视频，对照简单菜谱与精细化菜谱产物。" action={<Badge tone="success">{cases.length} 个真实案例</Badge>}/>
    <section className="replica-dish-strip" aria-label="菜谱视频样本">
      <div className="replica-strip-label"><span>01</span><div><strong>菜谱视频样本</strong><small>选择案例并加载对应产物</small></div></div>
      <div className="replica-dish-list">{cases.map((item,index)=>{const {name,recipe_id:id}=item;const itemMedia=recipeMedia[id]||{};return <button key={id} className={`replica-dish-card ${selected===id?'active':''}`} disabled={replicationBusy} onClick={()=>selectRecipe(id)}><span className={`replica-dish-thumb ${itemMedia.image?'has-image':''}`}>{itemMedia.image?<img src={itemMedia.image} alt={`${name}封面`}/>:<b>{name.slice(0,1)}</b>}<i><Play size={10} fill="currentColor"/></i><small>{itemMedia.video?'可播放':'无视频'}</small></span><span><strong>{name}</strong><em>NO. {String(index+1).padStart(2,'0')} · {item.category}</em></span></button>})}</div>
    </section>
    <div className="replica-workspace">
      <Card className="replica-video-panel">
        <div className="replica-panel-head"><div><h2>视频播放</h2><span>{recipeName} · {localVideo ? '本地预览' : '预置样本'}</span></div><div className="replica-tools"><label className="upload-btn"><Upload size={14}/>上传本地视频<input type="file" accept="video/*" onChange={e=>{ loadLocalVideo(e.target.files?.[0]); e.target.value = ''; }}/></label>{videoSource && <button onClick={()=>setVideoExpanded(true)}><Maximize2 size={12}/>放大视频</button>}</div></div>
        {videoSource?<div className="replica-video-wrap"><VideoPlayer key={`${caseName}-${videoSource}`} src={videoSource} poster={localVideo ? undefined : media.image} title={`${caseName}烹饪视频`} controls preload="metadata" playsInline onError={()=>setMediaError(true)} onLoadedMetadata={event=>setMediaDuration(Number.isFinite(event.currentTarget.duration) ? formatMediaTime(event.currentTarget.duration) : '未知')} /></div>:<div className="replica-video-empty"><FileVideo2 size={34}/><strong>该案例未提供视频文件</strong><span>菜谱样本仍可在右侧查看</span></div>}
        <div className="replica-source-note"><span>{localVideo?'LOCAL PREVIEW':videoSource?'REFERENCE VIDEO':'NO VIDEO'}</span><div><strong>{localVideo?.name ?? data.video}</strong><small>{localVideo ? '仅在浏览器本地预览，不会触发算法解析':videoSource?'视频资产来自参考工程':'真实数据中未提供可播放媒体'}</small></div></div>
        <div className="video-meta"><span>实际媒体时长<strong>{mediaError ? '播放失败' : videoSource ? mediaDuration || '读取中' : '未提供'}</strong></span><span>标准化步骤<strong>{standardSteps.length}</strong></span><span>精细化步骤<strong>{refinedSteps.length}</strong></span></div>
      </Card>
      <div ref={resultRef} className="replica-result-wrap">
        <Card className="recipe-result replica-result-panel">
          <div className="replica-panel-head"><div><h2>菜谱处理结果</h2><span>{media.video ? '预置菜谱样本' : '自定义菜谱'} · {recipeName}</span></div><div className="replica-tools"><button onClick={()=>setExpanded(true)}>放大</button><button onClick={requestFullscreen}><Maximize2 size={12}/>全屏</button><button onClick={()=>setPaused(value=>!value)}>{paused?<Play size={12}/>:<Pause size={12}/>} {paused?'继续':'暂停'}</button></div></div>
          {renderRecipeResult()}
          {!paused&&<div className="replica-result-actions">{tab==='rough'?<Button variant="secondary" disabled={replicationBusy||!detail?.layers.raw||!detail.editable?.raw} onClick={runReplication}>{replicationBusy?'正在生成…':'生成精细化菜谱'}</Button>:snapshot&&<span>精细化已自动保存 · 版本 {snapshot.revision}</span>}</div>}
          {stage&&<p role="status">{stage}</p>}
          <p className="replica-source-note">上传视频仅用于本地预览，不会自动触发解析。</p>
          {refinementError && <div className="recipe-library-notice" role="alert">{refinementError}</div>}
          {saveNotice && <div className="recipe-library-notice" role="status">{saveNotice}</div>}
        </Card>
      </div>
    </div>
    <Card className="parse-status"><SectionTitle title="处理说明" hint="菜谱细化服务 · SSE"/><p className="workspace-note">生成精细化菜谱后自动保存快照并继续生成图谱。上传视频仅用于本地预览。</p></Card>
    <ResultComparison originalSteps={refinedResult?standardSteps:[]} refinedSteps={refinedSteps}/>
    <WorkflowNavigation label="下一步：生成流程图" disabled={!detail||replicationBusy} onNext={()=>go('graph')}/>
    {expanded&&<div className="replica-modal-backdrop" role="dialog" aria-modal="true" aria-label="菜谱解析放大视图"><div className="replica-expanded-result"><div className="replica-modal-title"><div><span>ENLARGED RECIPE VIEW</span><h3>{caseName} · 菜谱解析结果</h3></div><button onClick={()=>setExpanded(false)}>关闭 ×</button></div>{renderRecipeResult(true)}</div></div>}
    {videoExpanded && videoSource && <div className="replica-modal-backdrop" role="dialog" aria-modal="true" aria-label="视频放大视图"><div className="replica-expanded-video"><div className="replica-modal-title"><div><span>ENLARGED VIDEO VIEW</span><h3>{recipeName} · 视频播放</h3></div><button onClick={()=>setVideoExpanded(false)}>关闭 ×</button></div><VideoPlayer src={videoSource} poster={localVideo ? undefined : media.image} title={`${recipeName}放大视频`} controls autoPlay playsInline /></div></div>}
  </>;

}