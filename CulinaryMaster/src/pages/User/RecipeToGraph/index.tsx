import { useEffect, useState } from 'react';
import { GitBranch } from 'lucide-react';
import type { StoredRecipe } from '../../../services/recipeStore';
import { loadRecipes, saveExternalPipelineMetadata } from '../../../services/recipeStore';
import { simulationRefreshEvent } from '../../../services/simulation/simulationEventBus';
import { getLayeredGraphSvg, importAutoRecipeGraph, runAutoRecipe } from '../../../services/cookingProcessApi';
import { GraphViewer } from '../../../components/Processing/GraphViewer';
import { cuisineTagValues } from '../../../services/recipeGraphResolver';
import { ProgressIndicator, type ProcessingStatus } from '../../../components/Processing/ProgressIndicator';
import { WorkflowNavigation } from '../../../components/Processing/WorkflowNavigation';
import { RecipeDisplay } from '../../../components/Processing/RecipeDisplay';
import { RecipeEntryPanel } from '../../../components/RecipeEntryPanel';
import type { StoredRecipe as EntryRecipe } from '../../../services/recipeStore';

interface RecipeToGraphProps {
  preloadRecipeId?: string;
  onRecipeSelected?: (recipeId: string) => void;
  onNext?: (recipeId: string) => void;
}

function recipeIngredients(recipe: StoredRecipe) {
  return recipe.refinedIngredients?.length
    ? recipe.refinedIngredients
    : recipe.ingredients.map(item => [item.name, item.amount || '', item.unit].filter(Boolean).join(' '));
}

export function RecipeToGraph({ preloadRecipeId, onRecipeSelected, onNext }: RecipeToGraphProps) {
  const [recipes, setRecipes] = useState(loadRecipes);
  const [selectedRecipeId, setSelectedRecipeId] = useState(preloadRecipeId ?? recipes[0]?.id ?? '');
  const [recipe, setRecipe] = useState<StoredRecipe | undefined>(() => recipes.find(item => item.id === (preloadRecipeId ?? recipes[0]?.id)));
  const [status, setStatus] = useState<ProcessingStatus>('idle');
  const [stage, setStage] = useState('');
  const [error, setError] = useState('');
  const [graph, setGraph] = useState<unknown>();
  const [svg, setSvg] = useState('');
  const [dishId, setDishId] = useState('');
  const [outputFilename, setOutputFilename] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    const refresh = () => setRecipes(loadRecipes());
    window.addEventListener(simulationRefreshEvent, refresh);
    return () => window.removeEventListener(simulationRefreshEvent, refresh);
  }, []);

  const handleRecipeSaved = (saved: EntryRecipe) => {
    setRecipes(loadRecipes());
    setSelectedRecipeId(saved.id);
    setRecipe(saved);
    setStatus('idle');
    setError('');
    setNotice(`已保存菜谱“${saved.name}”，现在可以继续生成流程图。`);
  };

  useEffect(() => {
    if (!preloadRecipeId) return;
    const next = recipes.find(item => item.id === preloadRecipeId);
    if (next) {
      setSelectedRecipeId(next.id);
      setRecipe(next);
      onRecipeSelected?.(next.id);
    }
  }, [preloadRecipeId, recipes]);

  const selectRecipe = (recipeId: string) => {
    const next = recipes.find(item => item.id === recipeId);
    setSelectedRecipeId(recipeId);
    setRecipe(next);
    setStatus('idle');
    setError('');
    setGraph(undefined);
    setSvg('');
    setDishId('');
    onRecipeSelected?.(recipeId);
  };

  const generateGraph = async () => {
    if (!recipe) return;
    const ingredients = recipeIngredients(recipe);
    const steps = recipe.refinedSteps.length ? recipe.refinedSteps : recipe.steps;
    if (!ingredients.length || !steps.length) {
      setStatus('error');
      setError('当前菜谱缺少食材或步骤，请补充食材与烹饪步骤后再生成流程图。');
      return;
    }
    setStatus('processing');
    setError('');
    setGraph(undefined);
    setSvg('');
    setDishId('');
    setStage('提交 8003 工艺流水线…');
    try {
      const run = await runAutoRecipe({ name: recipe.refinedRecipeName || recipe.name, ingredients, steps });
      if (run.status === 'pending_review') throw new Error(run.issues?.map(issue => issue.message).filter(Boolean).join('；') || '流水线结果需要人工审核');
      if (run.status !== 'ok' || !run.output_filename || !run.final_json) throw new Error(run.message || `流水线在 ${run.stage || '未知阶段'} 阶段失败`);
      setGraph(run.final_json);
      setOutputFilename(run.output_filename);
      const generatedDishId = String(run.final_json.dish?.dish_id ?? run.dish_id ?? '');
      setDishId(generatedDishId);
      setStage('导入 Neo4j 图谱…');
      const imported = await importAutoRecipeGraph(run.output_filename);
      const importedDishId = String(imported.dish_id ?? generatedDishId);
      if (!importedDishId) throw new Error('图谱已导入，但服务响应中缺少 dish_id，无法加载 SVG。');
      setDishId(importedDishId);
      const cuisines = cuisineTagValues(run.final_json?.tags);
      saveExternalPipelineMetadata(recipe.id, {
        dishId: importedDishId,
        outputFilename: run.output_filename,
        cuisineTags: cuisines.length ? cuisines : undefined,
        category: cuisines.length ? cuisines.join(' / ') : undefined,
      });
      if (importedDishId) {
        setStage('加载 SVG 图谱…');
        const visual = await getLayeredGraphSvg(importedDishId);
        setSvg(visual.svg);
      }
      setStage('图谱生成完成');
      setStatus('success');
    } catch (cause) {
      setStatus('error');
      setError(cause instanceof Error ? cause.message : '流程图生成失败');
    }
  };

  return <RecipeEntryPanel onSaved={handleRecipeSaved} onBatchImported={(imported, failed) => { setRecipes(loadRecipes()); setNotice(`已导入 ${imported} 个菜谱${failed ? `，${failed} 个文件未能读取` : ''}。`); }}>
    {({ openCreate, batchImportButton }) => <div className="user-processing-page page-recipe-to-graph">
    <header className="page-header"><div><div className="eyebrow">PROCESS GRAPH / 02</div><h1>流程查询</h1><p>将精细化菜谱提交至工艺流水线，导入 Neo4j 并展示分层 SVG 图谱。</p></div></header>
    <div className="processing-layout processing-layout-graph">
      <section className="card processing-control-panel r2g-input-card">
        <div className="processing-section-heading"><div><span>INPUT RECIPE</span><h2>选择菜谱</h2></div><GitBranch size={19} /></div>
        <div className="r2g-input-grid">
          <div className="r2g-input-left">
            <label className="processing-select-label">菜谱<select value={selectedRecipeId} onChange={event => selectRecipe(event.target.value)}><option value="">请选择菜谱</option>{recipes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
            <div className="processing-inline-actions"><button type="button" className="btn secondary" onClick={openCreate}>上传 / 新建菜谱</button>{batchImportButton}</div>
            {notice && <p className="workspace-note" role="status">{notice}</p>}
            {recipe ? <div className="processing-recipe-summary"><strong>{recipe.name}</strong><span>{recipe.category}</span><span>食材 {recipeIngredients(recipe).length} 项 · 步骤 {recipe.refinedSteps.length || recipe.steps.length} 步</span><b className={recipe.refinedSteps.length ? 'ready' : 'warning'}>{recipe.refinedSteps.length ? '已精细化' : '使用标准步骤'}</b></div> : <p className="workspace-note">请选择一个菜谱开始。</p>}
            <button type="button" className="btn primary processing-primary-action" onClick={generateGraph} disabled={!recipe || status === 'processing'}><GitBranch size={16} />{status === 'processing' ? '正在生成…' : '生成流程图'}</button>
            <ProgressIndicator status={status} currentStage={stage} error={error} />
          </div>
          <div className="r2g-input-right">
            {recipe ? <RecipeDisplay recipe={{ name: recipe.refinedRecipeName || recipe.name, category: recipe.category, ingredients: recipeIngredients(recipe), steps: recipe.refinedSteps.length ? recipe.refinedSteps : recipe.steps }} title="菜谱输入" subtitle="将提交到图谱流水线" collapsible /> : <div className="r2g-recipe-empty">请选择一个菜谱，食材与烹饪步骤会显示在这里。</div>}
          </div>
        </div>
      </section>
      <GraphViewer svg={svg} dishName={recipe?.name} dishId={dishId} />
    </div>
    {graph !== undefined && <section className="card processing-output-summary"><div className="processing-section-heading"><div><span>PIPELINE OUTPUT</span><h2>图谱生成结果</h2></div><small>{outputFilename}</small></div><div className="processing-metrics"><span>图谱 ID <b>{dishId || '—'}</b></span><span>输出文件 <b>{outputFilename || '—'}</b></span><span>SVG 状态 <b>{svg ? '已加载' : '暂无'}</b></span></div></section>}
    <WorkflowNavigation label="下一步：生成工艺文件" onNext={() => recipe && onNext?.(recipe.id)} disabled={!recipe || !onNext} />
    </div>}
  </RecipeEntryPanel>;
}
