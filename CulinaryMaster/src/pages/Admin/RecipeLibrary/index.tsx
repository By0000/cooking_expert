import { useEffect, useMemo, useState } from 'react';
import { ArrowLeft, ChevronRight, GitBranch, ImageOff, ListChecks, Maximize2, Minus, Pencil, Plus, RotateCcw, Search, Trash2, Utensils, Upload, ZoomIn, ZoomOut } from 'lucide-react';
import type { RecipeIngredient } from '../../../models/recipe';
import { graphCounts, pipelineRecipes } from '../../../mock/pipeline';
import { loadRecipes, recipeCuisineTags, recipeGraphDishId, recipeGraphSource, saveRecipes, type StoredRecipe } from '../../../services/recipeStore';
import { Badge, Button, Card, Modal, PageHeader } from '../../../components/UI';
import { ConfirmDialog } from '../../../components/ConfirmDialog';
import { RecipeEntryPanel } from '../../../components/RecipeEntryPanel';
import { startRecipeAnalysis } from '../../../services/simulation/recipeSimulation';
import { simulationRefreshEvent } from '../../../services/simulation/simulationEventBus';
import { getLayeredGraphSvg } from '../../../services/cookingProcessApi';
import '../../../styles/external-graph.css';

const recipeImages: Record<string, string> = { 宫保鸡丁: '/images/dishes/kung-pao-chicken.png', 西红柿炒鸡蛋: '/images/dishes/tomato-eggs.png' };

export function RecipeLibrary() {
  const [recipes, setRecipes] = useState<StoredRecipe[]>([]);
  const [query, setQuery] = useState('');
  const [selectedCuisine, setSelectedCuisine] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [notice, setNotice] = useState('');
  const [deleteDialog, setDeleteDialog] = useState<StoredRecipe | null>(null);

  useEffect(() => {
    const refresh = () => setRecipes(loadRecipes());
    refresh();
    window.addEventListener(simulationRefreshEvent, refresh);
    window.addEventListener('focus', refresh);
    return () => { window.removeEventListener(simulationRefreshEvent, refresh); window.removeEventListener('focus', refresh); };
  }, []);
  useEffect(() => {
    recipes.forEach(recipe => startRecipeAnalysis(recipe.id));
  }, [recipes]);
  const cuisineOptions = useMemo(() => {
    const cuisines = new Set<string>();
    recipes.forEach(recipe => recipeCuisineTags(recipe).forEach(cuisine => cuisines.add(cuisine)));
    return [...cuisines].sort((a, b) => a.localeCompare(b, 'zh-CN'));
  }, [recipes]);
  const filtered = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    return recipes.filter(recipe => {
      const matchesQuery = `${recipe.name} ${recipe.category}`.toLowerCase().includes(normalizedQuery);
      const matchesCuisine = !selectedCuisine || recipeCuisineTags(recipe).includes(selectedCuisine);
      return matchesQuery && matchesCuisine;
    });
  }, [recipes, query, selectedCuisine]);
  const selected = recipes.find(recipe => recipe.id === selectedId);
  const persist = (next: StoredRecipe[]) => { setRecipes(next); saveRecipes(next); };
  const handleRecipeSaved = (_recipe: StoredRecipe, mode: 'create' | 'edit' | 'import') => {
    setRecipes(loadRecipes());
    if (mode !== 'import') {
      setNotice(mode === 'edit' ? '菜谱已更新' : '菜谱已新增');
      window.setTimeout(() => setNotice(''), 2400);
    }
  };
  const handleBatchImported = (imported: number, failed: number) => {
    setRecipes(loadRecipes());
    setNotice(`批量导入完成：${imported} 个成功${failed ? `，${failed} 个失败` : ''}`);
    window.setTimeout(() => setNotice(''), 3000);
  };
  const remove = (recipe: StoredRecipe) => {
    setDeleteDialog(recipe);
  };
  const confirmRemove = () => {
    if (!deleteDialog) return;
    persist(recipes.filter(item => item.id !== deleteDialog.id));
    if (selectedId === deleteDialog.id) setSelectedId(null);
    setDeleteDialog(null);
    setNotice('菜谱已删除，操作仅影响当前浏览器。');
  };
  return <RecipeEntryPanel onSaved={handleRecipeSaved} onBatchImported={handleBatchImported}>{({ openCreate, openEdit, batchImportButton }) => selected ? <><RecipeDetail recipe={selected} onBack={() => setSelectedId(null)} onEdit={() => openEdit(selected)} onDelete={() => remove(selected)} /><ConfirmDialog open={Boolean(deleteDialog)} title="删除菜谱" message={deleteDialog ? `确定删除“${deleteDialog.name}”？此操作只会删除当前浏览器中的菜谱记录。` : ''} confirmText="删除" onConfirm={confirmRemove} onCancel={() => setDeleteDialog(null)} variant="danger" /></> : <>
    <PageHeader eyebrow="RECIPE LIBRARY / 05" title="菜谱库" description="管理标准化菜谱资源；修改内容保存在当前浏览器。" action={<div className="header-actions">{batchImportButton}<Button icon={Plus} onClick={openCreate}>新增菜谱</Button></div>} />
    <div className="admin-stats-panel"><div><strong>{recipes.length}</strong><span>总菜谱数</span></div><div><strong>{recipes.filter(item => item.status === 'ready').length}</strong><span>已就绪</span></div><div><strong>{recipes.filter(item => item.status === 'draft').length}</strong><span>草稿</span></div><div><strong>{new Set(recipes.map(item => item.category)).size}</strong><span>分类数</span></div><div><strong>{recipes.filter(item => item.refinedSteps.length > 0).length}</strong><span>已精细化</span></div></div>
    <div className="recipe-library-toolbar"><div><strong>{selectedCuisine ? `${selectedCuisine}菜谱` : '全部菜谱'} <Badge tone="blue">{filtered.length} / {recipes.length} 条</Badge></strong><span>可按知识图谱 L1 菜系标签筛选，预置样本作为初始资源</span></div><div className="recipe-library-filters"><label className="recipe-cuisine-filter"><span>菜系分类</span><select value={selectedCuisine} onChange={event => setSelectedCuisine(event.target.value)}><option value="">全部菜系</option>{cuisineOptions.map(cuisine => <option key={cuisine} value={cuisine}>{cuisine}</option>)}</select></label><label className="recipe-search"><Search size={15} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索菜谱名称或分类" /></label></div></div>
    {notice && <div className="recipe-library-notice">{notice}</div>}
    <div className="recipe-library-grid">{filtered.map(recipe => <RecipeCard key={recipe.id} recipe={recipe} onOpen={() => setSelectedId(recipe.id)} onEdit={() => openEdit(recipe)} onDelete={() => remove(recipe)} />)}</div>
    {filtered.length === 0 && <Card className="recipe-library-empty"><Search size={24} /><strong>没有找到匹配的菜谱</strong><span>{selectedCuisine ? `没有找到菜系“${selectedCuisine}”下的菜谱，可切换其他分类` : '尝试其他关键词，或新增一条菜谱'}</span></Card>}
    <ConfirmDialog open={Boolean(deleteDialog)} title="删除菜谱" message={deleteDialog ? `确定删除“${deleteDialog.name}”？此操作只会删除当前浏览器中的菜谱记录。` : ''} confirmText="删除" onConfirm={confirmRemove} onCancel={() => setDeleteDialog(null)} variant="danger" />
  </>}</RecipeEntryPanel>;
}

function RecipeCard({ recipe, onOpen, onEdit, onDelete }: { recipe: StoredRecipe; onOpen: () => void; onEdit: () => void; onDelete: () => void }) {
  const image = recipe.image ?? recipeImages[recipe.name];
  const statusLabel = recipe.status === 'processing' ? 'AI 优化处理中…' : recipe.status === 'ready' ? '已识别 · 已优化' : recipe.status === 'error' ? '分析异常' : '草稿';
  return <article className="recipe-library-card recipe-manage-card"><button className="recipe-card-open" onClick={onOpen}><div className="recipe-card-image">{image ? <img src={image} alt={`${recipe.name}菜谱图片`} /> : <div className="recipe-image-placeholder"><Utensils size={29} /><span>暂无图片</span></div>}<span className="recipe-card-category">{recipe.category}</span></div><div className="recipe-card-body"><div className="recipe-card-title"><strong>{recipe.name}</strong><ChevronRight size={16} /></div><div className="recipe-card-meta"><span><Utensils size={13} /> {recipe.ingredients.length} 种食材</span><span><ListChecks size={13} /> {recipe.steps.length} 步</span></div><div className="recipe-card-status"><span className={recipe.status === 'processing' ? 'is-processing' : 'is-ready'}><i />{statusLabel}</span><span className="is-ready"><i />ID: {recipe.id}</span></div></div></button><div className="recipe-card-actions"><button onClick={onEdit}><Pencil size={13} />编辑</button><button onClick={onDelete}><Trash2 size={13} />删除</button></div></article>;
}

function RecipeDetail({ recipe, onBack, onEdit, onDelete }: { recipe: StoredRecipe; onBack: () => void; onEdit: () => void; onDelete: () => void }) {
  const source = recipeGraphSource(recipe);
  const counts = source ? graphCounts(source.graph) : { phases: 0, steps: 0, tags: 0, abstracts: 0 };
  const image = recipe.image ?? recipeImages[recipe.name];
  const statusLabel = recipe.status === 'processing' ? 'AI 优化处理中…' : recipe.status === 'ready' ? '已识别 · 已优化' : recipe.status === 'error' ? '分析异常' : '草稿';
  return <><div className="recipe-detail-back"><button onClick={onBack}><ArrowLeft size={15} /> 返回菜谱库</button><span>菜谱库 <ChevronRight size={13} /> {recipe.name}</span></div><PageHeader eyebrow="RECIPE DETAIL / LIBRARY" title={recipe.name} description={`${recipe.category} · ${recipe.id}`} action={<Badge tone={recipe.status === 'ready' ? 'success' : recipe.status === 'processing' ? 'warning' : 'neutral'}>{statusLabel}</Badge>} /><div className="recipe-detail-hero"><div className="recipe-detail-cover">{image ? <img src={image} alt={`${recipe.name}菜谱图片`} /> : <ImageOff size={30} />}</div><div className="recipe-detail-summary"><span className="recipe-detail-kicker">RECIPE RESOURCE</span><h2>{recipe.name}</h2><p>统一管理食材与烹饪步骤，衔接精细化处理和工艺执行。</p><div className="recipe-detail-facts"><span><Utensils size={14} /> 食材 <strong>{recipe.ingredients.length} 种</strong></span><span><ListChecks size={14} /> 基础步骤 <strong>{recipe.steps.length} 步</strong></span><span><SparklesIcon /> 精细化步骤 <strong>{recipe.refinedSteps.length} 步</strong></span><span><GitBranch size={14} /> 工艺步骤 <strong>{counts.steps}</strong></span></div></div></div><div className="recipe-detail-actions"><Button variant="secondary" icon={Pencil} onClick={onEdit}>编辑菜谱</Button><Button variant="danger" icon={Trash2} onClick={onDelete}>删除菜谱</Button></div><div className="recipe-detail-grid"><Card className="recipe-detail-card"><div className="recipe-detail-card-title"><div><span className="home-section-kicker">INGREDIENTS</span><h3>食材信息</h3></div><Badge tone="neutral">{recipe.ingredients.length} 种</Badge></div><div className="recipe-ingredients">{recipe.ingredients.map((item, index) => <div className="recipe-ingredient-row" key={`${item.name}-${index}`}><span>{item.name}</span><b>{item.amount ? `${item.amount}${item.unit}` : '适量'}</b><small>{item.category === 'seasoning' ? '调味料' : '食材'}</small></div>)}</div></Card><Card className="recipe-detail-card"><div className="recipe-detail-card-title"><div><span className="home-section-kicker">COOKING STEPS</span><h3>烹饪步骤</h3></div><Badge tone="blue">{recipe.steps.length} 步</Badge></div><div className="recipe-steps-block">{recipe.steps.map((step, index) => <div className="recipe-step-line" key={`${step}-${index}`}><b>{String(index + 1).padStart(2, '0')}</b><span>{step}</span></div>)}</div></Card><Card className="recipe-detail-card"><div className="recipe-detail-card-title"><div><span className="home-section-kicker">REFINED STEPS</span><h3>已保存的精细化步骤</h3></div><Badge tone="blue">{recipe.refinedSteps.length} 步</Badge></div>{recipe.refinedSteps.length ? <div className="recipe-steps-block">{recipe.refinedSteps.map((step, index) => <div className="recipe-step-line" key={`${index}-${step}`}><b>{String(index + 1).padStart(2, '0')}</b><span>{step}</span></div>)}</div> : <div className="recipe-detail-empty"><strong>暂无精细化步骤</strong><span>完成复刻并保存后会显示在这里</span></div>}</Card><RecipeGraphPanel recipe={recipe} /></div></>;
}

function RecipeGraphPanel({ recipe }: { recipe: StoredRecipe }) {
  const [zoom, setZoom] = useState(1);
  const [expanded, setExpanded] = useState(false);
  const [svg, setSvg] = useState('');
  const [svgUrl, setSvgUrl] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const dishId = recipeGraphDishId(recipe);
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl = '';
    setLoading(true); setError(''); setSvg(''); setSvgUrl('');
    getLayeredGraphSvg(dishId, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      // The API historically returned an HTML section around the SVG for the
      // inline overview. Extract the XML root before using it as an <img>
      // source; an image/blob cannot parse a section-wrapped fragment.
      const start = result.svg.indexOf('<svg');
      const end = result.svg.lastIndexOf('</svg>');
      if (start < 0 || end < start) throw new Error('服务端返回的 SVG 图谱格式无效');
      let standaloneSvg = result.svg.slice(start, end + '</svg>'.length);
      if (!/<style(?:\s|>)/i.test(standaloneSvg)) {
        const rootEnd = standaloneSvg.indexOf('>');
        const styles = `<style>
          .layered-graph{background:#fbfcfe}.layer-label{fill:#697586;font:800 16px sans-serif}
          .layer-line{stroke:#dde3ea;stroke-width:1.2;stroke-dasharray:5 6}.edge{fill:none;stroke-width:2.1;opacity:.82}
          .graph-node{stroke-width:1.5}.dish-node{fill:#e6f4ee;stroke:#1f7a5a}.tag-node{fill:#fff8eb;stroke:#c18b21}
          .phase-node{fill:#eaf1fb;stroke:#4778b3}.abstract-node{fill:#f1eefb;stroke:#7661ad}
          .step-node{fill:#eef8f3;stroke:#52906f}.state-node{fill:#f8fafc;stroke:#8b97a7}
          .node-text{fill:#16202a;font:750 14px sans-serif;text-anchor:middle;dominant-baseline:middle;pointer-events:none}
        </style>`;
        if (rootEnd < 0) throw new Error('服务端返回的 SVG 根节点格式无效');
        standaloneSvg = `${standaloneSvg.slice(0, rootEnd + 1)}${styles}${standaloneSvg.slice(rootEnd + 1)}`;
      }
      setSvg(standaloneSvg);
      objectUrl = URL.createObjectURL(new Blob([standaloneSvg], { type: 'image/svg+xml' }));
      setSvgUrl(objectUrl);
    }).catch(cause => {
      if (!controller.signal.aborted && (cause as Error)?.name !== 'AbortError') setError(cause instanceof Error ? cause.message : 'SVG 图谱加载失败');
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [dishId]);
  const adjustZoom = (delta: number) => setZoom(value => Math.min(1.8, Math.max(.65, Number((value + delta).toFixed(2)))));
  const image = svgUrl ? <div className="recipe-svg-viewport"><img src={svgUrl} alt={`${recipe.name}服务端生成的分层流程图`} style={{ width: `${zoom * 100}%` }} /></div> : null;
  return <><Card className="recipe-detail-card recipe-detail-graph-card"><div className="recipe-detail-card-title"><div><span className="home-section-kicker">COOKING GRAPH / SVG</span><h3>烹饪流程图谱</h3></div><div className="recipe-graph-tools"><Badge tone={svg ? 'blue' : 'neutral'}>{loading ? '加载中' : svg ? '服务端 SVG' : '暂无图谱'}</Badge>{svg && <><button type="button" onClick={() => adjustZoom(-.15)} aria-label="缩小图谱"><ZoomOut size={14} /></button><span>{Math.round(zoom * 100)}%</span><button type="button" onClick={() => adjustZoom(.15)} aria-label="放大图谱"><ZoomIn size={14} /></button><button type="button" onClick={() => setZoom(1)} aria-label="重置图谱缩放"><RotateCcw size={13} /></button><button type="button" onClick={() => setExpanded(true)} aria-label="放大查看图谱"><Maximize2 size={13} /></button></>}</div></div>{image ?? <div className="recipe-detail-empty"><strong>{loading ? '正在读取 SVG 图谱' : '暂时无法显示图谱'}</strong><span>{error || `图谱服务中没有菜品 ${dishId} 的数据`}</span></div>}<p className="recipe-graph-note">图谱 ID：{dishId} · SVG 由 Python 服务端根据图数据库实时生成。</p></Card>{expanded && svg && <Modal className="recipe-graph-modal" title="烹饪流程图谱 · SVG 放大查看" onClose={() => setExpanded(false)} footer={<Button variant="secondary" onClick={() => setExpanded(false)}>关闭</Button>}><div className="recipe-graph-expanded"><div className="recipe-graph-expanded-tools"><span>当前缩放 {Math.round(zoom * 100)}%</span><button type="button" onClick={() => adjustZoom(-.15)}><Minus size={14} /> 缩小</button><button type="button" onClick={() => adjustZoom(.15)}><Plus size={14} /> 放大</button><button type="button" onClick={() => setZoom(1)}><RotateCcw size={13} /> 重置</button></div>{image}</div></Modal>}</>;
}

function SparklesIcon() { return <span style={{ color: '#6f8fbd' }}>✦</span>; }
