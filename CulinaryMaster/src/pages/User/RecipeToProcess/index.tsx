import { useEffect, useState } from 'react';
import { FileCode2 } from 'lucide-react';
import type { StoredRecipe } from '../../../services/recipeStore';
import { loadRecipes } from '../../../services/recipeStore';
import { DEVICE_TYPE_LABELS, loadDevices } from '../../../services/deviceStore';
import { generatePipelineProcess, type PipelineProcessResult } from '../../../services/processPipelineService';
import { loadProcesses, saveProcesses, type StoredProcessFile } from '../../../services/processStore';
import { ProcessFileViewer } from '../../../components/Processing/ProcessFileViewer';
import { ProgressIndicator, type ProcessingStatus } from '../../../components/Processing/ProgressIndicator';
import { WorkflowNavigation } from '../../../components/Processing/WorkflowNavigation';
import { RecipeDisplay } from '../../../components/Processing/RecipeDisplay';
import { MideaWorkflowViewer } from '../../../components/Processing/MideaWorkflowViewer';
import { simulationRefreshEvent } from '../../../services/simulation/simulationEventBus';

interface RecipeToProcessProps {
  preloadRecipeId?: string;
  onRecipeSelected?: (recipeId: string) => void;
  onProcessSaved?: (process: StoredProcessFile) => void;
  onNext?: (process: StoredProcessFile) => void;
}

export function RecipeToProcess({ preloadRecipeId, onRecipeSelected, onProcessSaved, onNext }: RecipeToProcessProps) {
  const [recipes, setRecipes] = useState(loadRecipes);
  const [devices] = useState(loadDevices);
  const [selectedDeviceId, setSelectedDeviceId] = useState(devices[0]?.id ?? '');
  const device = devices.find(item => item.id === selectedDeviceId);
  const [selectedRecipeId, setSelectedRecipeId] = useState(preloadRecipeId ?? recipes[0]?.id ?? '');
  const [recipe, setRecipe] = useState<StoredRecipe | undefined>(() => recipes.find(item => item.id === (preloadRecipeId ?? recipes[0]?.id)));
  const [status, setStatus] = useState<ProcessingStatus>('idle');
  const [stage, setStage] = useState('');
  const [error, setError] = useState('');
  const [process, setProcess] = useState<StoredProcessFile>();
  const [issues, setIssues] = useState<string[]>([]);

  useEffect(() => {
    const refresh = () => setRecipes(loadRecipes());
    window.addEventListener(simulationRefreshEvent, refresh);
    return () => window.removeEventListener(simulationRefreshEvent, refresh);
  }, []);

  useEffect(() => {
    if (!preloadRecipeId) return;
    const next = recipes.find(item => item.id === preloadRecipeId);
    if (next) { setSelectedRecipeId(next.id); setRecipe(next); onRecipeSelected?.(next.id); }
  }, [preloadRecipeId, recipes]);

  const selectRecipe = (recipeId: string) => {
    const next = recipes.find(item => item.id === recipeId);
    setSelectedRecipeId(recipeId);
    setRecipe(next);
    setProcess(undefined);
    setIssues([]);
    setStatus('idle');
    setError('');
    onRecipeSelected?.(recipeId);
  };

  const generateProcess = async () => {
    if (!recipe) return;
    if (!recipe.refinedSteps.length) {
      setStatus('error');
      setError('当前菜谱尚未保存精细化步骤，请先在视频转菜谱页面完成精细化。');
      return;
    }
    if (!device) {
      setStatus('error');
      setError('当前没有可用设备。请选择已有设备；若列表为空，请先确认设备资源已准备就绪。');
      return;
    }
    setStatus('processing');
    setStage('提交 8003 工艺流水线…');
    setError('');
    try {
      const current = loadProcesses();
      const version = `v${current.filter(item => item.recipeId === recipe.id && item.deviceId === device.id).length + 1}.0.0`;
      setStage('生成候选设备动作并导入图谱…');
      const result: PipelineProcessResult = await generatePipelineProcess(recipe, device, version);
      saveProcesses([...loadProcesses(), result.file]);
      setProcess(result.file);
      setIssues(result.status === 'generated' ? (device.deviceType === 'robot' ? result.file.robotWarnings : result.file.mideaWarnings) ?? [] : result.issues);
      onProcessSaved?.(result.file);
      if (result.status === 'failed') {
        setStatus('error');
        setError(result.issues.join('；') || '工艺文件生成失败');
      } else {
        setStage(result.status === 'pending_review'
          ? '已提交，等待人工审核'
          : result.graphError ? `工艺文件生成完成；图谱导入提示：${result.graphError}` : '工艺文件生成完成');
        setStatus(result.status === 'pending_review' ? 'success' : 'success');
      }
    } catch (cause) {
      setStatus('error');
      setError(cause instanceof Error ? cause.message : '工艺文件生成失败');
    }
  };

  const download = () => {
    if (!process) return;
    const content = process.commands.join('\n');
    const extension = process.deviceType === 'robot' ? 'txt' : 'json';
    const url = URL.createObjectURL(new Blob([content], { type: 'text/plain;charset=utf-8' }));
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `${recipe?.name ?? 'recipe'}-${process.version}-${process.deviceType}.${extension}`;
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  };

  const viewerSteps = process?.steps ?? [];
  return <div className="user-processing-page page-recipe-to-process">
    <header className="page-header"><div><div className="eyebrow">PROCESS FILE / 03</div><h1>工艺查询</h1><p>将精细化菜谱转化为设备候选动作、执行步骤和可下载的工艺文件。</p></div></header>
    <div className="processing-layout processing-layout-process">
      <section className="card processing-control-panel r2p-input-card">
        <div className="processing-section-heading"><div><span>INPUT RECIPE</span><h2>选择菜谱和设备</h2></div><FileCode2 size={19} /></div>
        <div className="r2p-input-grid">
          <div className="r2p-input-left">
            <label className="processing-select-label">菜谱<select value={selectedRecipeId} onChange={event => selectRecipe(event.target.value)}><option value="">请选择菜谱</option>{recipes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
            <label className="processing-select-label">设备<select value={selectedDeviceId} onChange={event => { setSelectedDeviceId(event.target.value); setProcess(undefined); }}><option value="">请选择设备</option>{devices.map(item => <option key={item.id} value={item.id}>{item.name} · {DEVICE_TYPE_LABELS[item.deviceType]}</option>)}</select></label>
            {recipe ? <div className="processing-recipe-summary"><strong>{recipe.name}</strong><span>精细化步骤 {recipe.refinedSteps.length} 步 · 标准步骤 {recipe.steps.length} 步</span><b className={device ? 'ready' : 'warning'}>{device ? `设备：${device.name}` : '请选择设备'}</b></div> : <p className="workspace-note">请选择一个菜谱开始。</p>}
            <button type="button" className="btn primary processing-primary-action" onClick={generateProcess} disabled={!recipe || !device || status === 'processing'}><FileCode2 size={16} />{status === 'processing' ? '正在生成…' : '生成工艺文件'}</button>
            <ProgressIndicator status={status} currentStage={stage} error={error} />
          </div>
          <div className="r2p-input-right">
            {recipe ? <RecipeDisplay recipe={{ name: recipe.refinedRecipeName || recipe.name, category: recipe.category, ingredients: recipe.refinedIngredients?.length ? recipe.refinedIngredients : recipe.ingredients.map(item => [item.name, item.amount || '', item.unit].filter(Boolean).join(' ')), steps: recipe.refinedSteps.length ? recipe.refinedSteps : recipe.steps }} title="工艺输入" subtitle="候选动作将基于这些步骤生成" collapsible /> : <div className="r2p-recipe-empty">请选择一个菜谱，食材与烹饪步骤会显示在这里。</div>}
          </div>
        </div>
      </section>
      {process ? process.deviceType === 'robot' ? <ProcessFileViewer title={`${recipe?.name ?? '菜谱'} · ${process.version} · 机械臂`} content={process.commands.join('\n')} steps={viewerSteps} warnings={issues} onDownload={download} /> : <MideaWorkflowViewer title={`${recipe?.name ?? '菜谱'} · ${process.version} · 微蒸烤`} steps={process.workflowSteps ?? []} warnings={issues} onDownload={download} /> : <section className="card processing-empty-large"><FileCode2 size={35} /><strong>选择菜谱和设备并生成工艺文件</strong><span>候选动作和人工核对项会在这里显示。</span></section>}
    </div>
    {process && <section className="card processing-output-summary"><div className="processing-section-heading"><div><span>PROCESS STATUS</span><h2>工艺文件已保存</h2></div><small>{DEVICE_TYPE_LABELS[process.deviceType]} · {process.source === 'external' ? '8003 外部流水线' : '本地生成'}</small></div><div className="processing-metrics"><span>版本 <b>{process.version}</b></span><span>步骤 <b>{process.steps.length}</b></span><span>状态 <b>{process.pipelineStatus ?? process.status}</b></span></div></section>}
    <WorkflowNavigation label="下一步：进入执行中心" onNext={() => process && onNext?.(process)} disabled={!process || process.status === 'failed' || !process?.steps.length || !onNext} />
  </div>;
}
