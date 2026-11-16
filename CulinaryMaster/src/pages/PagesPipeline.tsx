import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowRight, Bot, Check, FileCode2, FileVideo2, Flame, Maximize2, Pause, Play, Send, Settings2, Upload } from 'lucide-react';
import type { PageKey, RecipeCaseName } from '../types/cooking';
import { graphCounts, graphStepRows, pipelineRecipes, type PipelineRecipe } from '../mock/pipeline';
import { Badge, Button, Card, PageHeader, Progress, SectionTitle, StatCard } from '../components/UI';
import { loadDevices } from '../services/deviceStore';
import { loadProcesses, saveProcesses } from '../services/processStore';
import { generatePipelineProcess } from '../services/processPipelineService';
import { loadRecipes, saveExternalPipelineMetadata, saveRefinedRecipe as saveStoredRefinedRecipe } from '../services/recipeStore';
import { publishSimulationEvent } from '../services/simulation/simulationEventBus';
import { refineRecipe, type RefinementRecipe } from '../services/recipeRefinementService';
import type { StoredVideo } from '../services/videoStore';
import { VideoPlayer } from '../components/Processing/VideoPlayer';

const cases = Object.keys(pipelineRecipes) as RecipeCaseName[];
const stages = ['输入读取', '标准化菜谱', '精细化菜谱', '分层流程图谱', '标准工艺流程', '设备执行文件'];
const stepsOf = (value: unknown): string[] => Array.isArray(value) ? value.map(String) : [];
const dataOf = (name: RecipeCaseName) => pipelineRecipes[name];
const formatMediaTime = (seconds: number) => `${Math.floor(seconds / 60).toString().padStart(2,'0')}:${Math.floor(seconds % 60).toString().padStart(2,'0')}`;

const recipeIngredientText = (item: any) => typeof item === 'string' ? item : [item?.name, item?.amount == null ? '' : `${item.amount}${item.unit ?? ''}`].filter(Boolean).join(' ');
const recipeMedia: Record<RecipeCaseName, { video?: string; image?: string }> = {
  宫保鸡丁: { video: '/videos/kung-pao-chicken.mp4', image: '/images/dishes/kung-pao-chicken.png' },
  西红柿炒鸡蛋: { video: '/videos/tomato-eggs.mp4', image: '/images/dishes/tomato-eggs.png' },
  酸辣土豆肉丝: {},
  青椒炒肉丝: {},
};

type StandardFileNode = { label: string; children?: StandardFileNode[] };

const standardAtomOverrides: Record<string, string[]> = {
  '鸡丁加入淀粉、料酒，拌匀，腌制10分钟。': ['鸡丁切块', '加入淀粉', '加入料酒', '搅拌均匀', '腌制'],
  '黄瓜切丁，葱切段。': ['黄瓜切丁', '葱姜切段'],
  '热锅，加入30ml油，加热至180℃。': ['锅中加油', '加热至适宜温度'],
  '放入鸡丁，翻炒40s至变色。': ['放入鸡丁', '翻炒40秒', '鸡丁变色'],
  '放入葱段，翻炒15s。': ['放入葱段', '翻炒15秒'],
  '放入黄瓜丁，翻炒45s。': ['放入黄瓜丁', '翻炒45秒', '混合炒制'],
  '加入酱油15ml、醋15ml、盐3g，翻炒均匀55秒。': ['加入酱油15ml', '加入醋15ml', '加入调味料', '翻炒均匀'],
  '放入熟花生米，翻炒25s。': ['加入熟花生米', '翻炒25秒'],
  '关火，盛出装盘。': ['关闭火源', '盛盘装饰'],
};

function standardAtoms(stepName: string): string[] {
  const override = standardAtomOverrides[stepName];
  if (override) return override;
  const clean = stepName.replace(/[。；;]+$/g, '');
  const parts = clean.split(/[，,；;]/).map(part => part.trim()).filter(Boolean);
  return parts.flatMap(part => {
    const withSeconds = part.replace(/(\d+)s\b/g, '$1秒');
    const compound = withSeconds.match(/^(加入|放入|倒入)(.+)$/);
    if (compound?.[2].includes('、')) {
      return compound[2].split('、').filter(Boolean).map(object => `${compound[1]}${object}`);
    }
    if (withSeconds === '拌匀') return ['搅拌均匀'];
    return [withSeconds.replace(/至变色$/, '变色')];
  });
}

export function buildStandardProcessFile(graph: any): string {
  const dishName = String(graph.dish?.name ?? '菜品');
  const metadata: StandardFileNode[] = (graph.tags ?? []).map((tag: any) => ({ label: `${tag.dimension}_${tag.value}` }));
  const phases: StandardFileNode[] = (graph.phases ?? []).map((phase: any) => {
    const abstracts = (graph.abstracts?.[String(phase.ord)] ?? []).map((abstract: any, abstractIndex: number) => {
      if (!abstract.name) return null;
      const abstractId = `${graph.dish.dish_id}_ph${phase.ord}_ab${abstractIndex}`;
      const steps: StandardFileNode[] = (graph.steps?.[abstractId] ?? []).flatMap((step: any) => standardAtoms(String(step.name ?? ''))).map((label: string) => ({ label }));
      return { label: abstract.name, children: steps };
    }).filter(Boolean) as StandardFileNode[];
    return { label: phase.name, children: abstracts };
  }).filter((phase: StandardFileNode) => phase.label && phase.children?.length);
  const render = (nodes: StandardFileNode[], prefix = ''): string[] => nodes.flatMap((node, index) => {
    const isLast = index === nodes.length - 1;
    const branch = isLast ? '└── ' : '├── ';
    const lines = [`${prefix}${branch}${node.label}()`];
    if (node.children?.length) lines.push(...render(node.children, `${prefix}${isLast ? '    ' : '│   '}`));
    return lines;
  });
  return [`${dishName}()`, ...render([...metadata, ...phases])].join('\n');
}

export function LegacyOverview({ go, caseName, setCaseName }: { go: (p: PageKey) => void; caseName: RecipeCaseName; setCaseName: (name: RecipeCaseName) => void }) {
  const data = dataOf(caseName); const counts = graphCounts(data.graph); const standard = stepsOf(data.standardized.steps); const refined = stepsOf(data.refined.steps); const calls = data.robot.split('\n').filter(line => line.startsWith('device.')).length;
  return <><PageHeader eyebrow="SYSTEM COCKPIT / 00" title="智能烹饪运行驾驶舱" description="真实流水线产物总览：菜谱、图谱与机械臂执行文件。" action={<Badge tone="success">真实产物 · 可追溯</Badge>}/><div className="system-health"><div><span className="health-dot"/><p>标准化菜谱<strong>已生成</strong></p></div><div><span className="health-dot"/><p>知识图谱<strong>已组装</strong></p></div><div><span className="health-dot"/><p>设备映射<strong>已生成</strong></p></div><div className="health-time"><span>当前案例</span><strong>{caseName}</strong></div></div><Card className="current-task"><div className="task-heading"><div><span className="hero-kicker">CURRENT RECIPE PIPELINE</span><h2>当前菜谱链路</h2></div><label>案例<select value={caseName} onChange={e=>setCaseName(e.target.value as RecipeCaseName)}>{cases.map(name=><option key={name}>{name}</option>)}</select></label></div><div className="task-body"><div className="dish-visual"><div className="dish-glow"><Flame size={38}/><span>{caseName.slice(0,1)}</span></div><div><small>{data.category}</small><h3>{caseName}</h3><p>输入文件 <strong>{data.video}</strong></p><p>精细化步骤 <strong>{refined.length}</strong></p></div></div><div className="lifecycle"><div className="lifecycle-top"><span>真实产物链</span><b>100%</b></div><div className="lifecycle-flow">{stages.map((stage,i)=><div className="life-step done" key={stage}><span><Check size={13}/></span><strong>{stage}</strong>{i<stages.length-1&&<i/>}</div>)}</div><Progress value={100} color="green"/><button className="task-link" onClick={()=>go('replication')}>进入复刻工作台 <ArrowRight size={14}/></button></div></div></Card><div className="stats-grid cockpit-stats"><StatCard label="标准化步骤" value={String(standard.length)} detail="standardized.steps" tone="blue"/><StatCard label="精细化步骤" value={String(refined.length)} detail="refined.steps" tone="green"/><StatCard label="图谱阶段" value={String(counts.phases)} detail={`${counts.abstracts} abstracts`} tone="orange"/><StatCard label="图谱步骤" value={String(counts.steps)} detail={`${counts.tags} tags`} tone="red"/><StatCard label="设备调用行" value={String(calls)} detail="BtbuCookingDeviceAPI" tone="blue"/></div><div className="cockpit-bottom"><Card><SectionTitle title="系统链路" hint="真实输出对象"/><div className="knowledge-bars">{stages.map((stage,i)=><div key={stage}><p><span>{String(i+1).padStart(2,'0')} · {stage}</span><strong>{['输入文件','standardized.json','refined.json','phases / abstracts','steps / states','robot.txt'][i]}</strong></p><i><b style={{width:`${100-i*8}%`}}/></i></div>)}</div></Card><Card><SectionTitle title="当前案例数据" hint="graph.dish / graph.steps"/><div className="empty-log"><FileCode2 size={24}/><strong>{data.video}</strong><span>{data.graph.dish?.dish_id} · {counts.steps} steps</span></div></Card><Card><SectionTitle title="图谱标签" hint="graph.tags"/><div className="device-compact">{(data.graph.tags??[]).slice(0,4).map((tag:any)=><div key={`${tag.dimension}-${tag.value}`}><span className="device-small-icon"><Flame size={16}/></span><p><strong>{tag.dimension}</strong><small><i/>{tag.value}</small></p></div>)}</div></Card></div></>;
}

export function Replication({ go, caseName, setCaseName, selectedVideo, onRecipeSaved, showExternalPipeline = true }: { go: (p: PageKey) => void; caseName: RecipeCaseName; setCaseName: (name: RecipeCaseName) => void; selectedVideo?: StoredVideo; onRecipeSaved?: (recipeId: string) => void; showExternalPipeline?: boolean }) {
  const [tab, setTab] = useState<'rough' | 'refined'>('rough');
  const [paused, setPaused] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [videoExpanded, setVideoExpanded] = useState(false);
  const [localVideo, setLocalVideo] = useState<{ name: string; url: string }>();
  const [mediaDuration, setMediaDuration] = useState('');
  const [saveNotice, setSaveNotice] = useState('');
  const [mediaError, setMediaError] = useState(false);
  const [replicationStage, setReplicationStage] = useState(0);
  const [replicationBusy, setReplicationBusy] = useState(false);
  const [refinedResult, setRefinedResult] = useState<RefinementRecipe | null>(null);
  const [refinementError, setRefinementError] = useState('');
  const [pipelineBusy, setPipelineBusy] = useState(false);
  const [pipelineNotice, setPipelineNotice] = useState('');
  const [pipelineError, setPipelineError] = useState('');
  const refinementAbortRef = useRef<AbortController | null>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  const boundRecipe = useMemo(() => selectedVideo ? loadRecipes().find(recipe => recipe.id === selectedVideo.recipeId) : undefined, [selectedVideo]);
  const sourceName = selectedVideo ? boundRecipe?.sourceName : caseName;
  const recipeName = boundRecipe?.name ?? caseName;
  const source = sourceName ? pipelineRecipes[sourceName] : undefined;
  // Custom recipes use their existing steps as mock output; no new facts are inferred.
  const data: PipelineRecipe = source ?? {
    standardized: { dish_id: boundRecipe?.id, name: recipeName, ingredients: boundRecipe?.ingredients ?? [], steps: boundRecipe?.steps ?? [] },
    refined: { name: recipeName, ingredients: boundRecipe?.ingredients ?? [], steps: boundRecipe?.steps ?? [] },
    category: boundRecipe?.category ?? '未分类', video: selectedVideo?.title ?? '', duration: '', graph: {}, robot: '',
  };
  const media = recipeMedia[sourceName as RecipeCaseName] ?? {};
  const standardSteps = stepsOf(data.standardized.steps);
  const baseRefinedSteps = stepsOf(data.refined.steps);
  const refinementRequested = refinedResult !== null || replicationBusy || Boolean(refinementError);
  const refinedSteps = refinedResult?.steps ?? (refinementRequested ? standardSteps : baseRefinedSteps);
  const refineReport = refinementRequested ? [] : (Array.isArray(data.refined._refine_report) ? data.refined._refine_report : []);
  const outputIngredients: string[] = (refinedResult?.ingredients ?? data.refined.ingredients ?? []).map(recipeIngredientText);
  const processorOutput = { name: refinedResult?.name ?? String(data.refined.name ?? ''), ingredients: outputIngredients, steps: refinedSteps };
  const refineRows = refinedSteps.map((refined, index) => {
    const trace = refineReport[index] ?? {};
    const original = String(trace.original ?? standardSteps[index] ?? '');
    return { index, original, refined, categories: Array.isArray(trace.task_category) ? trace.task_category : [], appliedTask: trace.applied_task as string | null, changed: original !== refined };
  });

  const changedCount = refineRows.filter(row => row.changed).length;
  const videoSource = localVideo?.url ?? (selectedVideo ? selectedVideo.url : media.video);

  useEffect(() => {
    setRefinedResult(null);
    setRefinementError('');
    setPipelineBusy(false);
    setPipelineNotice('');
    setPipelineError('');
    setReplicationBusy(false);
    setReplicationStage(0);
  }, [sourceName, selectedVideo?.recipeId, caseName]);

  useEffect(() => () => refinementAbortRef.current?.abort(), []);

  useEffect(() => () => {
    if (localVideo) URL.revokeObjectURL(localVideo.url);
  }, [localVideo]);

  useEffect(() => { setMediaDuration(''); setMediaError(false); }, [videoSource]);

  const chooseCase = (name: RecipeCaseName) => {
    setCaseName(name);
    setPaused(false);
    setLocalVideo(undefined);
  };

  const loadLocalVideo = (file?: File) => {
    if (!file) return;
    setLocalVideo({ name: file.name, url: URL.createObjectURL(file) });
  };

  const requestFullscreen = async () => {
    try {
      if (!resultRef.current?.requestFullscreen) throw new Error('Fullscreen unavailable');
      await resultRef.current.requestFullscreen();
    } catch {
      setExpanded(true);
    }
  };

  const saveRefinedRecipe = () => {
    try {
      const recipeId = selectedVideo?.recipeId ?? String(data.standardized.dish_id);
      const saved = saveStoredRefinedRecipe(recipeId, {
        name: processorOutput.name,
        ingredients: outputIngredients,
        steps: refinedSteps,
      });
      setSaveNotice(saved ? '当前精细化输出已保存到菜谱库' : '关联菜谱已删除，请返回视频库重新绑定');
      if (saved) onRecipeSaved?.(recipeId);
    } catch {
      setSaveNotice('保存失败，请检查浏览器本地存储空间');
    }
  };

  const runExternalPipeline = async () => {
    if (pipelineBusy || !refinedResult) return;
    const recipeId = selectedVideo?.recipeId ?? String(data.standardized.dish_id ?? '');
    const recipe = loadRecipes().find(item => item.id === recipeId);
    const device = loadDevices().find(item => item.capability.includes('BtbuCookingDeviceAPI'));
    if (!recipe) { setPipelineError('当前精细化菜谱没有关联到本地菜谱记录，请先保存精细化菜谱。'); return; }
    if (!device) { setPipelineError('当前没有可用于生成工艺文件的兼容设备资源，请检查可用设备后重试。'); return; }
    const saved = saveStoredRefinedRecipe(recipeId, { name: processorOutput.name, ingredients: outputIngredients, steps: refinedSteps });
    if (!saved) { setPipelineError('精细化菜谱保存失败，请检查关联菜谱。'); return; }
    const pipelineRecipe = loadRecipes().find(item => item.id === recipeId);
    if (!pipelineRecipe) { setPipelineError('菜谱记录在流水线提交前已不存在。'); return; }
    setPipelineBusy(true); setPipelineError(''); setPipelineNotice('正在提交外部流水线：结构化、机械臂映射与图谱导入…');
    try {
      const files = loadProcesses();
      const version = `v${files.filter(file => file.recipeId === pipelineRecipe.id && file.deviceId === device.id).length + 1}.0.0`;
      const result = await generatePipelineProcess(pipelineRecipe, device, version);
      saveProcesses([...loadProcesses(), result.file]);
      if (result.file.externalDishId || result.file.externalOutputFilename) {
        saveExternalPipelineMetadata(pipelineRecipe.id, {
          dishId: result.file.externalDishId,
          outputFilename: result.file.externalOutputFilename,
          cuisineTags: result.status === 'generated' ? result.cuisineTags : undefined,
        });
      }
      if (result.status === 'pending_review') {
        setPipelineNotice(`流水线已进入待审核队列：${result.issues.join('；') || '请到工艺文件库查看审核状态。'}`);
      } else if (result.status === 'failed') {
        setPipelineNotice(`流水线执行失败，已保留失败记录：${result.issues.join('；')}`);
      } else {
        setPipelineNotice(`外部工艺已生成并保存为 ${result.file.version}；${result.graphError ? `图谱导入提示：${result.graphError}` : '图谱已导入'}。`);
      }
    } catch (error) {
      setPipelineError(error instanceof Error ? error.message : '外部流水线调用失败');
    } finally {
      setPipelineBusy(false);
    }
  };

  const runReplication = () => {
    if (replicationBusy) return;
    refinementAbortRef.current?.abort();
    setReplicationBusy(true);
    setRefinementError('');
    setRefinedResult(null);
    setReplicationStage(1);
    const recipeId = String(data.standardized.dish_id ?? selectedVideo?.recipeId ?? '');
    const input: RefinementRecipe = {
      name: recipeName,
      ingredients: (data.standardized.ingredients ?? boundRecipe?.ingredients ?? []).map(recipeIngredientText),
      steps: standardSteps,
    };
    publishSimulationEvent({ domain: 'replication', type: 'replication.stage', recipeId, recipeName, phase: '分析视频动作', progress: 15, message: '分析视频动作：' + recipeName });
    const controller = new AbortController();
    refinementAbortRef.current = controller;
    refineRecipe(input, {
      signal: controller.signal,
      onStart: () => {
        setReplicationStage(1);
      },
      onProgress: (event) => {
        const stage = event.stage === 'formatting' ? 1 : event.stage === 'classifying' ? 2 : event.stage === 'predicting' ? 3 : 4;
        setReplicationStage(stage);
        const labels = ['', '标准化菜谱', '识别步骤任务', '生成精细化步骤', '细化结果已完成'];
        publishSimulationEvent({ domain: 'replication', type: 'replication.stage', recipeId, recipeName, phase: labels[stage], progress: Math.round(stage / 4 * 100), message: `${labels[stage]}：${recipeName}` });
      },
    }).then((result) => {
      setRefinedResult(result);
      setReplicationStage(4);
      publishSimulationEvent({ domain: 'replication', type: 'replication.stage', recipeId, recipeName, phase: '生成精细化工艺', progress: 100, message: '精细化菜谱已生成：' + recipeName });
    }).catch((error: unknown) => {
      if ((error as Error)?.name === 'AbortError') return;
      setRefinementError(error instanceof Error ? error.message : '菜谱细化失败');
      setReplicationStage(0);
    }).finally(() => setReplicationBusy(false));
  };

  const renderRecipeResult = (modal = false) => paused ? <div className="replica-paused"><Pause size={42}/><strong>结果展示已暂停</strong><span>点击“继续”恢复标准化与精细化内容</span></div> : <>
    <div className="result-tabs replica-tabs"><button className={tab==='rough'?'active':''} onClick={()=>setTab('rough')}>简单菜谱</button><button className={tab==='refined'?'active':''} onClick={()=>setTab('refined')}>精细化菜谱</button><Badge tone="blue">本地样本</Badge></div>
    {tab==='rough'?<div className="replica-result-grid">
      <aside className="replica-recipe-index">
        <span className="column-index">01 / SIMPLE RECIPE OUTPUT</span>
        <h3>{recipeName}</h3>
        <p>{data.category}</p>
        <div className="replica-facts"><span>食材<strong>{data.standardized.ingredients?.length ?? 0}</strong></span><span>步骤<strong>{standardSteps.length}</strong></span><span>时间戳<strong>未提供</strong></span></div>
        <h4>简单菜谱食材</h4>
        <div className="replica-ingredient-chips">{(data.standardized.ingredients??[]).map((item:any,index:number)=><span key={`${item.name??item}-${index}`}>{recipeIngredientText(item)}{typeof item!=='string'&&item.category&&<small>{item.category === 'seasoning' ? '调味料' : '食材'}</small>}</span>)}</div>
      </aside>
      <div className="replica-step-column">
        <div className="recipe-status"><span>菜谱内容：<b>菜名、食材与步骤</b></span><span>步骤时间：<b>源数据未标注</b></span></div>
        <div className={`recipe-steps ${modal?'modal-steps':''}`}>{standardSteps.map((step,i)=><article key={`rough-${i}`} className="recipe-step recipe-step-static"><div className="step-number">{String(i+1).padStart(2,'0')}</div><div><strong>烹饪步骤 {i + 1}</strong><span>视频时间 --:-- · 源数据未标注</span><p>{step}</p></div></article>)}</div>
      </div>
    </div>:<div className="recipe-service-output">
      <div className="service-output-head"><div><span>REFINED RECIPE / SERVICE</span><h3>精细化菜谱</h3><p>{refinedResult ? '已通过 cooking-process 菜谱细化服务生成。' : '点击生成按钮后调用 cooking-process 菜谱细化服务。'}</p></div><Badge tone="blue">可保存到菜谱库</Badge></div>
      <div className="service-output-metrics"><div><span>烹饪步骤</span><strong>{refinedSteps.length}</strong></div><div><span>食材数量</span><strong>{outputIngredients.length}</strong></div><div><span>更新步骤</span><strong>{changedCount}</strong></div></div>
      <div className="service-output-grid">
        <aside className="output-recipe-fields">
          <div className="output-field"><span>菜谱名称</span><strong>{processorOutput.name}</strong></div>
          <div className="output-field"><span>食材与用量</span><ol>{outputIngredients.map((ingredient,index)=><li key={`${ingredient}-${index}`}>{ingredient}</li>)}</ol></div>
        </aside>
        <section className="output-step-field">
          <div className="output-field-title"><div><span>精细化烹饪步骤</span></div><small>核对后保存至菜谱库</small></div>
          <div className={`refined-output-steps ${modal?'modal-steps':''}`}>{refineRows.map(row=><article key={`refined-${row.index}`} className="refined-output-step refined-output-step-static"><div className="refined-step-head"><span>步骤 {row.index + 1}</span><b className={row.changed?'processed':'retained'}>{row.changed?'已细化':'保留原步骤'}</b></div><p>{row.refined}</p>{row.changed&&<div className="original-step"><span>简单菜谱原步骤</span><del>{row.original}</del></div>}</article>)}</div>
        </section>
      </div>
    </div>}
  </>;

  return <>
    <PageHeader eyebrow="VIDEO REPLICATION / 01" title="烹饪大师复刻" description="选择真实样本视频，对照简单菜谱与精细化菜谱产物。" action={<Badge tone="success">{cases.length} 个真实案例</Badge>}/>
    <section className="replica-dish-strip" aria-label="菜谱视频样本">
      <div className="replica-strip-label"><span>01</span><div><strong>菜谱视频样本</strong><small>选择案例并加载对应产物</small></div></div>
      <div className="replica-dish-list">{cases.map((name,index)=>{const item=dataOf(name);const itemMedia=recipeMedia[name];return <button key={name} className={`replica-dish-card ${sourceName===name?'active':''}`} onClick={()=>chooseCase(name)}><span className={`replica-dish-thumb ${itemMedia.image?'has-image':''}`}>{itemMedia.image?<img src={itemMedia.image} alt={`${name}封面`}/>:<b>{name.slice(0,1)}</b>}<i><Play size={10} fill="currentColor"/></i><small>{itemMedia.video?'可播放':'无视频'}</small></span><span><strong>{name}</strong><em>NO. {String(index+1).padStart(2,'0')} · {item.category}</em></span></button>})}</div>
    </section>
    <div className="replica-workspace">
      <Card className="replica-video-panel">
        <div className="replica-panel-head"><div><h2>视频播放</h2><span>{recipeName} · {localVideo || selectedVideo?.source === 'local' ? '本地预览' : '预置样本'}</span></div><div className="replica-tools"><label className="upload-btn"><Upload size={14}/>上传本地视频<input type="file" accept="video/*" onChange={e=>{ loadLocalVideo(e.target.files?.[0]); e.target.value = ''; }}/></label>{videoSource && <button onClick={()=>setVideoExpanded(true)}><Maximize2 size={12}/>放大视频</button>}</div></div>
        {videoSource?<div className="replica-video-wrap"><VideoPlayer key={`${caseName}-${videoSource}`} src={videoSource} poster={localVideo || selectedVideo?.source === 'local' ? undefined : selectedVideo?.image ?? media.image} title={`${caseName}烹饪视频`} controls preload="metadata" playsInline onError={()=>setMediaError(true)} onLoadedMetadata={event=>setMediaDuration(Number.isFinite(event.currentTarget.duration) ? formatMediaTime(event.currentTarget.duration) : '未知')} /></div>:<div className="replica-video-empty"><FileVideo2 size={34}/><strong>该案例未提供视频文件</strong><span>菜谱样本仍可在右侧查看</span></div>}
        <div className="replica-source-note"><span>{localVideo?'LOCAL PREVIEW':selectedVideo?'SELECTED VIDEO':videoSource?'REFERENCE VIDEO':'NO VIDEO'}</span><div><strong>{localVideo?.name ?? selectedVideo?.title ?? data.video}</strong><small>{localVideo || selectedVideo?.source === 'local' ? '仅在浏览器本地预览，不会触发算法解析':videoSource?'视频资产来自参考工程':'真实数据中未提供可播放媒体'}</small></div></div>
        <div className="video-meta"><span>实际媒体时长<strong>{mediaError ? '播放失败' : videoSource ? mediaDuration || '读取中' : '未提供'}</strong></span><span>标准化步骤<strong>{stepsOf(data.standardized.steps).length}</strong></span><span>精细化步骤<strong>{stepsOf(data.refined.steps).length}</strong></span></div>
      </Card>
      <div ref={resultRef} className="replica-result-wrap">
        <Card className="recipe-result replica-result-panel">
          <div className="replica-panel-head"><div><h2>菜谱处理结果</h2><span>{source ? '预置菜谱样本' : '自定义菜谱'} · {recipeName}</span></div><div className="replica-tools"><button onClick={()=>setExpanded(true)}>放大</button><button onClick={requestFullscreen}><Maximize2 size={12}/>全屏</button><button onClick={()=>setPaused(value=>!value)}>{paused?<Play size={12}/>:<Pause size={12}/>} {paused?'继续':'暂停'}</button></div></div>
          {renderRecipeResult()}
          {!paused&&<div className="replica-result-actions">{tab==='rough'?<Button variant="secondary" disabled={replicationBusy} onClick={()=>{ runReplication(); setTab('refined'); }}>{replicationBusy ? '正在生成…' : '生成精细化菜谱'}</Button>:<><Button variant="secondary" onClick={saveRefinedRecipe} disabled={!refinedResult || replicationBusy || pipelineBusy}>保存精细化菜谱</Button>{showExternalPipeline && <Button onClick={runExternalPipeline} disabled={!refinedResult || replicationBusy || pipelineBusy}>{pipelineBusy ? '正在提交流水线…' : '生成外部工艺文件'}</Button>}</>}{replicationBusy && <span className="replication-stage-note">阶段 {replicationStage}/4：{['', '分析视频动作', '识别步骤任务', '生成精细化步骤', '细化结果已完成'][replicationStage]}</span>}</div>}
          <p className="replica-source-note">输入来自当前简单菜谱，精细化步骤由 cooking-process Stage 1 服务生成。上传视频仍仅用于本地预览，不会自动触发解析。</p>
          {refinementError && <div className="recipe-library-notice" role="alert">{refinementError}</div>}
          {saveNotice && <div className="recipe-library-notice" role="status">{saveNotice}</div>}
          {pipelineError && <div className="execution-task-error" role="alert">{pipelineError}</div>}
          {pipelineNotice && <div className="recipe-library-notice" role="status">{pipelineNotice}</div>}
        </Card>
      </div>
    </div>
    <Card className="parse-status"><SectionTitle title="处理说明" hint="cooking-process Stage 1 · SSE" /><p className="workspace-note">选择视频与关联菜谱后，点击“生成精细化菜谱”调用 cooking-process 的菜谱细化服务。服务完成后可核对并保存到菜谱库；上传视频仍仅用于本地预览，不会自动触发视频解析。</p></Card>
    {expanded&&<div className="replica-modal-backdrop" role="dialog" aria-modal="true" aria-label="菜谱解析放大视图"><div className="replica-expanded-result"><div className="replica-modal-title"><div><span>ENLARGED RECIPE VIEW</span><h3>{caseName} · 菜谱解析结果</h3></div><button onClick={()=>setExpanded(false)}>关闭 ×</button></div>{renderRecipeResult(true)}</div></div>}
    {videoExpanded && videoSource && <div className="replica-modal-backdrop" role="dialog" aria-modal="true" aria-label="视频放大视图"><div className="replica-expanded-video"><div className="replica-modal-title"><div><span>ENLARGED VIDEO VIEW</span><h3>{recipeName} · 视频播放</h3></div><button onClick={()=>setVideoExpanded(false)}>关闭 ×</button></div><VideoPlayer src={videoSource} poster={localVideo || selectedVideo?.source === 'local' ? undefined : selectedVideo?.image ?? media.image} title={`${recipeName}放大视频`} controls autoPlay playsInline /></div></div>}
  </>;
}

type KnowledgeNodeKind = 'dish' | 'tag' | 'phase' | 'abstract' | 'step';
type KnowledgeNode = { id: string; label: string; kicker: string; kind: KnowledgeNodeKind; layer: number; branch: number; rowId?: string };
type KnowledgeEdge = { source: string; target: string; relation: '标签' | '阶段' | '抽象' | '步骤' | '下一步'; branch: number };
type KnowledgeGraphModel = { layers: KnowledgeNode[][]; edges: KnowledgeEdge[] };

const graphBranchColors = ['#c18b21', '#4778b3', '#7661ad', '#52906f', '#b45f6a', '#2f8f9d', '#8b6f47', '#6f8f3a', '#9a63a9', '#cc6f2d'];

function buildKnowledgeGraph(graph: any): KnowledgeGraphModel {
  // The overview intentionally stops at L4. State input/output fields remain
  // available in the inspector below, but are not rendered as graph layers.
  const layers: KnowledgeNode[][] = Array.from({ length: 5 }, () => []);
  const edges: KnowledgeEdge[] = [];
  const dishId = String(graph.dish?.dish_id ?? 'dish');
  const dishNodeId = `dish:${dishId}`;
  layers[0].push({ id: dishNodeId, label: graph.dish?.name ?? dishId, kicker: 'DISH', kind: 'dish', layer: 0, branch: 0 });
  (graph.tags ?? []).forEach((tag: any, index: number) => {
    const id = `tag:${dishId}:${index}`;
    layers[1].push({ id, label: `${tag.dimension}:${tag.value}`, kicker: 'TAG', kind: 'tag', layer: 1, branch: index });
    edges.push({ source: dishNodeId, target: id, relation: '标签', branch: index });
  });
  (graph.phases ?? []).forEach((phase: any, phaseIndex: number) => {
    const phaseId = `phase:${dishId}:${phase.ord}`;
    layers[2].push({ id: phaseId, label: phase.name, kicker: `PHASE ${String(phase.ord).padStart(2, '0')}`, kind: 'phase', layer: 2, branch: phaseIndex });
    edges.push({ source: dishNodeId, target: phaseId, relation: '阶段', branch: phaseIndex });
    (graph.abstracts?.[String(phase.ord)] ?? []).forEach((abstract: any, abstractIndex: number) => {
      const abstractId = `${dishId}_ph${phase.ord}_ab${abstractIndex}`;
      const abstractNodeId = `abstract:${abstractId}`;
      layers[3].push({ id: abstractNodeId, label: abstract.name, kicker: 'ABSTRACT', kind: 'abstract', layer: 3, branch: phaseIndex });
      edges.push({ source: phaseId, target: abstractNodeId, relation: '抽象', branch: phaseIndex });
      const localStepIds = new Map<string, string>();
      const steps = graph.steps?.[abstractId] ?? [];
      steps.forEach((step: any) => localStepIds.set(String(step.step_id), `step:${abstractId}/${step.step_id}`));
      steps.forEach((step: any) => {
        const rowId = `${abstractId}/${step.step_id}`;
        const stepNodeId = `step:${rowId}`;
        layers[4].push({ id: stepNodeId, label: step.name, kicker: String(step.step_id), kind: 'step', layer: 4, branch: phaseIndex, rowId });
        edges.push({ source: abstractNodeId, target: stepNodeId, relation: '步骤', branch: phaseIndex });
        (step.depends_on ?? []).forEach((dependency: unknown) => {
          const source = localStepIds.get(String(dependency));
          if (source) edges.push({ source, target: stepNodeId, relation: '下一步', branch: phaseIndex });
        });
      });
    });
  });
  return { layers, edges };
}

function LayeredKnowledgeGraph({ model, selectedId, onSelect }: { model: KnowledgeGraphModel; selectedId: string; onSelect: (rowId: string) => void }) {
  // Compact, responsive geometry keeps all five layers in one in-card view.
  const nodeWidth = 116;
  const nodeHeight = 44;
  const maxPerRow = 10;
  const columnGap = 12;
  const rowGap = 54;
  const layerGap = 36;
  const railWidth = 105;
  const graphWidth = railWidth + maxPerRow * nodeWidth + (maxPerRow - 1) * columnGap + 40;
  const positions = new Map<string, { x: number; y: number }>();
  const layerTops: number[] = [];
  let cursorY = 54;
  model.layers.forEach((nodes, layerIndex) => {
    layerTops[layerIndex] = cursorY;
    const rows = Math.max(1, Math.ceil(nodes.length / maxPerRow));
    nodes.forEach((node, index) => {
      const row = Math.floor(index / maxPerRow);
      const rowStart = row * maxPerRow;
      const nodesInRow = Math.min(maxPerRow, nodes.length - rowStart);
      const rowWidth = nodesInRow * nodeWidth + Math.max(0, nodesInRow - 1) * columnGap;
      const x = railWidth + (graphWidth - railWidth - 52 - rowWidth) / 2 + (index % maxPerRow) * (nodeWidth + columnGap);
      positions.set(node.id, { x, y: cursorY + row * rowGap });
    });
    cursorY += rows * rowGap + layerGap;
  });
  const graphHeight = cursorY - layerGap + 58;
  const layerLabels = ['L0 菜品', 'L1 标签', 'L2 阶段', 'L3 抽象步骤', 'L4 具体步骤'];
  const shorten = (text: string, limit = 16) => text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
  const edgeColor = (edge: KnowledgeEdge) => edge.relation === '下一步' ? '#2196f3' : graphBranchColors[edge.branch % graphBranchColors.length];
  const edgeMarker = (edge: KnowledgeEdge) => edge.relation === '下一步' ? 'kg-arrow-next' : `kg-arrow-${edge.branch % graphBranchColors.length}`;
  const edgePath = (edge: KnowledgeEdge) => {
    const source = positions.get(edge.source);
    const target = positions.get(edge.target);
    if (!source || !target) return '';
    if (edge.relation === '下一步') {
      const sx = source.x + nodeWidth / 2;
      const tx = target.x + nodeWidth / 2;
      const y = source.y;
      const arch = Math.max(34, Math.abs(tx - sx) * .15);
      return `M ${sx} ${y} C ${sx} ${y - arch}, ${tx} ${target.y - arch}, ${tx} ${target.y}`;
    }
    const sx = source.x + nodeWidth / 2;
    const sy = source.y + nodeHeight;
    const tx = target.x + nodeWidth / 2;
    const ty = target.y;
    const middle = sy + (ty - sy) / 2;
    return `M ${sx} ${sy} C ${sx} ${middle}, ${tx} ${middle}, ${tx} ${ty}`;
  };
  return <div className="knowledge-graph-viewport"><svg className="knowledge-layered-svg" viewBox={`0 0 ${graphWidth} ${graphHeight}`} role="img" aria-label="烹饪流程图">
    <defs>{graphBranchColors.map((color, index) => <marker key={color} id={`kg-arrow-${index}`} markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill={color}/></marker>)}<marker id="kg-arrow-next" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#2196f3"/></marker></defs>
    {layerTops.map((top, index) => <g key={layerLabels[index]}><text className="kg-layer-label" x="18" y={top + 25}>{layerLabels[index]}</text><line className="kg-layer-line" x1="116" y1={top + 29} x2={graphWidth - 28} y2={top + 29}/></g>)}
    <g className="kg-edges">{model.edges.map((edge, index) => <path key={`${edge.source}-${edge.target}-${edge.relation}-${index}`} className={`kg-edge relation-${edge.relation}`} d={edgePath(edge)} stroke={edgeColor(edge)} markerEnd={`url(#${edgeMarker(edge)})`}><title>{edge.relation}</title></path>)}</g>
    <g className="kg-nodes">{model.layers.flat().map(node => { const position = positions.get(node.id)!; const isStep = node.kind === 'step' && node.rowId; const isSelected = Boolean(node.rowId && node.rowId === selectedId); const activate = () => node.rowId && onSelect(node.rowId); return <g key={node.id} transform={`translate(${position.x} ${position.y})`} className={`kg-node kg-node-${node.kind}${isSelected ? ' selected' : ''}${isStep ? ' interactive' : ''}`} role={isStep ? 'button' : undefined} tabIndex={isStep ? 0 : undefined} onClick={isStep ? activate : undefined} onKeyDown={isStep ? event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); activate(); } } : undefined}><title>{node.label}</title><rect width={nodeWidth} height={nodeHeight} rx="9"/><text className="kg-node-kicker" x={nodeWidth / 2} y="18">{node.kicker}</text><text className="kg-node-label" x={nodeWidth / 2} y="39">{shorten(node.label, 17)}</text></g>; })}</g>
  </svg></div>;
}

export function KnowledgeModeling({ go, caseName='宫保鸡丁' as RecipeCaseName }: { go:(p:PageKey)=>void; caseName?:RecipeCaseName }) {
  const data = dataOf(caseName);
  const rows = useMemo(() => graphStepRows(data.graph), [data.graph]);
  const graphModel = useMemo(() => buildKnowledgeGraph(data.graph), [data.graph]);
  const standardProcessFile = useMemo(() => buildStandardProcessFile(data.graph), [data.graph]);
  const [selectedId, setSelectedId] = useState('');
  const selected = rows.find((row: any) => row.rowId === selectedId) || rows[0];
  useEffect(() => setSelectedId(rows[0]?.rowId ?? ''), [caseName, rows]);
  return <>
    <PageHeader eyebrow="COOKING KNOWLEDGE MODEL / 02" title="烹饪知识建模" description="复刻真实工程的分层图生成逻辑，展示菜品、标签、阶段、抽象步骤与具体步骤关系。" action={<Badge tone="success">{caseName}-graph.json</Badge>}/>
    <div className="model-summary knowledge-summary"><div><span>L1 标签</span><strong>{data.graph.tags?.length ?? 0}</strong></div><div><span>L2 阶段</span><strong>{data.graph.phases?.length ?? 0}</strong></div><div><span>L3 抽象步骤</span><strong>{graphCounts(data.graph).abstracts}</strong></div><div><span>L4 具体步骤</span><strong>{rows.length}</strong></div><div><span>图关系</span><strong>{graphModel.edges.length}</strong></div></div>
    <Card className="knowledge-graph-card"><div className="knowledge-graph-heading"><SectionTitle title="烹饪流程图" hint="点击 L4 具体步骤可联动下方结构详情"/><Badge tone="blue">L0-L4</Badge></div><div className="knowledge-legend" aria-label="图谱图例"><span className="dish">菜品</span><span className="tag">标签</span><span className="phase">阶段</span><span className="abstract">抽象步骤</span><span className="step">具体步骤</span><i className="next">下一步</i></div><LayeredKnowledgeGraph model={graphModel} selectedId={selected?.rowId ?? ''} onSelect={setSelectedId}/><div className="knowledge-graph-foot"><span>图谱 ID <code>{data.graph.dish?.dish_id}</code></span><span>关系按真实字段生成：标签 / 阶段 / 抽象 / 步骤 / 下一步</span></div></Card>
    <div className="knowledge-detail-layout"><Card className="knowledge-structure-card"><SectionTitle title="标准工艺文件" hint="菜品元数据、阶段、抽象步骤与原子操作"/><pre className="standard-process-file">{standardProcessFile}</pre></Card>
      <Card className="knowledge-inspector-card"><SectionTitle title="步骤节点详情" hint="graph.steps 原始字段"/>{selected ? <><div className="inspector-breadcrumb"><span>{selected.phase.name}</span><i>→</i><span>{selected.abstract.name}</span><i>→</i><b>{selected.step_id}</b></div><div className="inspector-step-title"><span>L4 STEP</span><h2>{selected.name}</h2></div><div className="inspector-properties"><div><span>actions</span><p>{selected.actions?.length ? selected.actions.map((action: string) => <b key={action}>{action}</b>) : <em>未标注</em>}</p></div><div><span>times</span><p>{selected.times?.length ? selected.times.map((time: string) => <b key={time}>{time}</b>) : <em>未标注</em>}</p></div><div><span>depends_on</span><p>{selected.depends_on?.length ? selected.depends_on.map((dependency: string) => <b key={dependency}>{dependency}</b>) : <em>无前置依赖</em>}</p></div></div><div className="inspector-state-flow"><article><span>INPUT STATE</span><strong>{selected.input_state?.name ?? '未标注'}</strong><small>category · {selected.input_state?.category || '未标注'}</small><small>source · {selected.input_state?.source || '未标注'}</small></article><i>→</i><article><span>OUTPUT STATE</span><strong>{selected.output_state?.name ?? '未标注'}</strong><small>category · {selected.output_state?.category || '未标注'}</small><small>produced_in · {selected.output_state?.produced_in || '未标注'}</small></article></div><div className="inspector-identity"><span>前端定位键</span><code>{selected.rowId}</code><small>仅用于区分不同抽象步骤内重复的真实 step_id，不改写源数据。</small></div></> : <div className="empty">当前图谱没有具体步骤</div>}<Button icon={ArrowRight} onClick={() => go('execution')}>进入执行中心</Button></Card></div>
    <div className="model-status"><span>当前映射：{selected?.rowId ?? '—'}</span><b>{selected?.phase?.name ?? '—'}</b><b>原始 depends_on 与状态字段已保留</b></div>
  </>;
}

export function ProcessExecution({ caseName='宫保鸡丁' as RecipeCaseName }: { caseName?:RecipeCaseName }) {
  const [tab,setTab]=useState<'process'|'file'>('process'); const [generated,setGenerated]=useState(false); const [sent,setSent]=useState(false); const data=dataOf(caseName); const rows=graphStepRows(data.graph); const warnings=data.robot.split('\n').filter(line=>line.includes('警告')||line.includes('WARNING')).length;
  return <><PageHeader eyebrow="PROCESS EXECUTION / 03" title="执行中心" description="查看真实 robot_function_mapper 输出；不宣称已连接设备。" action={<Badge tone={sent?'success':'warning'}>{sent?'已标记为待发送':'待人工核对'}</Badge>}/><Card className="device-selector"><SectionTitle title="目标设备" hint="已验证的设备 API"/><div className="device-options"><label className="selected"><input type="radio" checked readOnly/>机械臂 / BtbuCookingDeviceAPI</label></div></Card><div className="execution-layout"><Card className="execution-file"><div className="result-tabs"><button className={tab==='process'?'active':''} onClick={()=>setTab('process')}>标准工艺流程</button><button className={tab==='file'?'active':''} onClick={()=>setTab('file')}>执行文件</button><Badge tone="blue">{caseName}-robot.txt</Badge></div>{tab==='process'?<div className="execution-steps">{rows.map((item:any)=><div key={item.rowId}><span>{item.step_id}</span><strong>{item.name}</strong><small>{item.actions?.join(' · ')||'无动作标注'}</small></div>)}</div>:<pre className="instruction-code">{generated?data.robot:'点击“加载执行文件”后显示真实输出'}</pre>}<div className="dispatch-actions"><Button variant="secondary" icon={Settings2} onClick={()=>{setGenerated(true);setTab('file')}}>加载执行文件</Button><Button icon={Send} disabled={!generated} onClick={()=>setSent(true)}>标记待发送</Button></div></Card><Card className="execution-status"><SectionTitle title="设备执行状态" hint="静态展示，不代表实时通信"/><div className="execution-device-head"><div className="function-badge"><Bot size={18}/></div><div><h3>机械臂</h3><span>{sent?'已标记执行文件':'待人工核对'}</span></div><Badge tone={sent?'success':'neutral'}>{sent?'待发送':'离线展示'}</Badge></div><div className="execution-kv"><div><span>执行文件</span><b>{caseName}-robot.txt</b></div><div><span>设备接口</span><b>BtbuCookingDeviceAPI</b></div><div><span>动作调用</span><b>{data.robot.split('\n').filter(line=>line.startsWith('device.')).length} 行</b></div><div><span>人工核对警告</span><b>{warnings} 条</b></div></div><Progress value={sent?25:0}/></Card></div><Card className="execution-log"><SectionTitle title="执行文件摘要" hint="robot_function_mapper 输出"/><div className="log-panel"><div><span>source</span><b>{caseName}-robot.txt</b></div><div><span>状态</span><b>{generated?'文件已加载，尚未连接设备':'等待加载真实文件'}</b></div></div></Card></>;
}
