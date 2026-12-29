import React, { useEffect, useRef, useState } from 'react';
import { api, postBody, runJob } from './api.js';
import { Badge, Button, Card, ConfirmDialog, Empty, Ingredients, Modal, ProcessTree } from './components.jsx';
import { managedRecipes } from './catalog.js';
import { Icon } from './components.jsx';
import { RefineComparison } from './recipe-diff.jsx';
import { LayeredRecipeGraph } from './layered.jsx';
import { chinese, label, recipeName, recipeCompileStep, recipeCompileSteps } from './presentation.js';
import { downloadDocument } from './process.jsx';
import kungPaoCover from './assets/kung-pao-chicken.png';
import tomatoEggsCover from './assets/tomato-eggs.png';

const recipeCovers = { 宫保鸡丁: kungPaoCover, 西红柿炒鸡蛋: tomatoEggsCover };

export function Outcome({ result, onSelect, onReview }) {
  const [downloadError, setDownloadError] = useState('');
  async function download(suffix, name) {
    setDownloadError('');
    try { downloadDocument(await api(`/api/recipes/${encodeURIComponent(result.recipe_id)}/${suffix}`), name); }
    catch (error) { setDownloadError(`${name}下载失败：${error.message}`); }
  }
  if (!result) return null;
  if (result.status === 'ok' && result.refinement_status) return <div className="notice info" role="status"><strong>{result.refinement_status === 'manual' ? '人工精细化修订已保存' : '原始菜谱已保存'}</strong><p>{result.refinement_status === 'manual' ? '人工版本已保留，自动精细化不会覆盖。' : '精细化任务已登记，将由后台处理。可继续浏览或上传其他菜谱。'}</p><button className="button secondary small" onClick={() => onSelect(result.recipe_id)}>查看菜谱</button></div>;
  return <div className="notice info" role="status"><Badge value={result.status}/><p>{chinese(result.message || result.failure?.error_message, result.status === 'pending_review' ? '内容已保存到人工审核队列，请检查并批准。' : result.status === 'duplicate_conflict' ? '已有同名菜谱且内容不同，原资产未被覆盖。' : '处理结束，请查看菜谱或审核记录。')}</p>{result.recipe_id && ['HIT', 'MISS'].includes(result.status) && <div><strong>三份文件已保存</strong>{[['refined', '精细化菜谱'], ['graph.json', '图谱'], ['process', '标准工艺']].map(([suffix, name]) => <button key={suffix} className="button secondary small" onClick={() => download(suffix, name)}>下载{name}</button>)}</div>}{downloadError && <p role="alert">{downloadError}</p>}{result.recipe_id && <button className="button secondary small" onClick={() => onSelect(result.recipe_id)}>查看菜谱</button>}{result.review_id && <button className="button primary small" onClick={() => onReview(result.review_id)}>前往审核</button>}</div>;
}

export function RecipeLibrary({ onSelect, onCreate, refreshToken = 0, initialRecipes = [] }) {
  const [rows, setRows] = useState(managedRecipes(initialRecipes)), [error, setError] = useState('');
  const [catalog, setCatalog] = useState(managedRecipes(initialRecipes));
  const [filter, setFilter] = useState({ q: '', category: '' });
  const [refresh, setRefresh] = useState(0), [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    api('/api/recipes', { signal: controller.signal }).then(data => setCatalog(managedRecipes(data))).catch(e => { if (e.name !== 'AbortError') setError(e.message); });
    return () => controller.abort();
  }, [refresh, refreshToken]);
  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setBusy(true);
      api('/api/recipes?' + new URLSearchParams(filter), { signal: controller.signal }).then(data => setRows(managedRecipes(data))).catch(e => { if (e.name !== 'AbortError') setError(e.message); }).finally(() => { if (!controller.signal.aborted) setBusy(false); });
    }, 250);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [filter, refresh, refreshToken]);
  const field = (key, value) => setFilter(old => ({ ...old, [key]: value }));
  async function lifecycle(row) {
    setBusy(true); setError('');
    try { await api(`/api/recipes/${encodeURIComponent(row.recipe_id)}/${row.deleted ? 'restore' : 'soft-delete'}`, postBody({})); setRefresh(x => x + 1); setConfirming(null); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  return <><Card className="recipe-library-surface" title="菜谱资源" actions={<Button icon="plus" onClick={onCreate}>新增菜谱</Button>}>
    <div className="filter-bar"><label>搜索<input value={filter.q} onChange={e => field('q', e.target.value)} placeholder="菜名或编号"/></label><label>分类<select value={filter.category} onChange={e => field('category', e.target.value)}><option value="">全部分类</option>{[...new Set(catalog.map(row => row.category).filter(Boolean))].sort().map(category => <option key={category} value={category}>{category}</option>)}</select></label><button className="button secondary" onClick={() => setRefresh(x => x + 1)}>刷新</button></div>
    {error && <p className="notice danger" role="alert">{chinese(error, '菜谱查询失败，请重试。')}</p>}{busy && <p className="muted" role="status">正在处理…</p>}
    {rows.length ? <div className="recipe-library-grid">{rows.map(row => <article className="recipe-library-card recipe-manage-card" key={row.recipe_id}><button className="recipe-card-open" onClick={() => onSelect(row.recipe_id)}><div className="recipe-card-image">{recipeCovers[row.name] ? <img src={recipeCovers[row.name]} alt={row.name}/> : <div className="recipe-image-placeholder"><Icon name="chef" size={29}/><span>暂无图片</span></div>}<span className="recipe-card-category">{chinese(row.category, '未分类')}</span></div><div className="recipe-card-body"><div className="recipe-card-title"><strong>{recipeName(row)}</strong><Icon name="arrow" size={16}/></div><div className="recipe-card-meta"><span>{row.layers?.canonical ? '已保存标准菜谱' : '历史菜谱'}</span><span>第 {row.revision} 版</span></div><div className="recipe-card-status"><Badge value={row.asset_state}/><span>{row.layers?.process ? '标准工艺已保存' : '标准工艺缺失'}</span></div></div></button><div className="recipe-card-actions"><button onClick={() => onSelect(row.recipe_id)}>查看与编辑</button><button disabled={busy} onClick={() => row.deleted ? lifecycle(row) : setConfirming(row)}>{row.deleted ? '恢复菜谱' : '逻辑删除'}</button></div></article>)}</div> : <Empty title="没有匹配菜谱" text="可调整搜索词或分类。"/>}
  </Card><ConfirmDialog open={Boolean(confirming)} title="逻辑删除菜谱" message={<><p>确认将“{recipeName(confirming)}”移入回收站？只做逻辑删除，全部历史资产仍保留，可随时恢复。</p>{error && <p role="alert" className="notice danger">{chinese(error, '操作失败，请重试。')}</p>}</>} busy={busy} confirmText="移入回收站" onCancel={() => setConfirming(null)} onConfirm={() => lifecycle(confirming)}/></>;
}

export function LayerDocument({ value, layer, category }) {
  if (value == null) return <p className="muted">此历史层尚未保存，不会自动生成。</p>;
  if (typeof value === 'string') return <pre className="raw-text">{value}</pre>;
  if (layer === 'process') return <ProcessTree node={value.root_function}/>;
  const steps = Array.isArray(value.steps) ? value.steps : Object.values(value.steps || {}).flat();
  const ingredients = value.ingredients || value.recipeIngredient || [], instructions = steps.length ? steps : value.recipeInstructions || [];
  return <section className={`recipe-display recipe-display-${layer}`}><header className="recipe-display-heading"><div><span className="section-kicker">{label(layer, '菜谱内容')}</span><h3>{chinese(value.name, '菜谱记录')}</h3></div>{(category || value.category) && <span className="badge">{chinese(category || value.category)}</span>}</header><div className="recipe-detail-grid"><div><h3>食材与用量 <small>{ingredients.length} 项</small></h3><Ingredients items={ingredients}/></div><div><h3>烹饪步骤 <small>{instructions.length} 步</small></h3><ol className="recipe-step-cards">{instructions.map((step, i) => <li key={i}><b>{String(i + 1).padStart(2, '0')}</b><p>{chinese(typeof step === 'string' ? step : step.name)}</p></li>)}</ol></div></div></section>;
}

export function RecipeDetail({ detail, onChanged, onReview, onSelect, onDownload }) {
  const [layer, setLayer] = useState('raw'), [editor, setEditor] = useState(''), [versions, setVersions] = useState([]);
  const [category, setCategory] = useState(detail?.metadata?.category || ''), [tags, setTags] = useState(detail?.metadata?.tags?.join('、') || '');
  const [error, setError] = useState(''), [busy, setBusy] = useState(false);
  if (!detail) return <Empty/>;
  const id = encodeURIComponent(detail.recipe_id);
  async function saveMetadata() {
    setBusy(true); setError('');
    try { await api('/api/recipes/' + id, { ...postBody({ category, tags: tags.split(/[、,，\n]/).map(x => x.trim()).filter(Boolean) }), method: 'PATCH' }); await onChanged(); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function loadVersions() {
    setError(''); try { const data = await api(`/api/recipes/${id}/assets`); setVersions(data.versions); } catch (e) { setError(e.message); }
  }
  return <Card className="section-space recipe-detail-card" title="菜谱详情与四层内容" description={recipeName(detail)}>
    <div className="recipe-detail-hero"><div className="recipe-detail-cover">{recipeCovers[detail.name] ? <img src={recipeCovers[detail.name]} alt={detail.name}/> : <><Icon name="chef" size={40}/><span>暂无图片</span></>}</div><div className="recipe-detail-summary"><span className="recipe-detail-kicker">菜谱资源</span><h2>{recipeName(detail)}</h2><p>统一管理食材与烹饪步骤，衔接精细化处理和工艺执行。</p><div className="recipe-detail-facts"><span>分类 <strong>{detail.metadata?.category || '未分类'}</strong></span><span>食材 <strong>{detail.layers?.canonical?.ingredients?.length ?? '未记录'}</strong></span><span>阶段 <strong>{detail.layers?.canonical?.phases?.length ?? '未记录'}</strong></span><span>标准工艺 <strong>{detail.layers?.process ? '已保存' : '缺失'}</strong></span></div></div></div>
    <div className="result-strip"><Badge value={detail.asset_state}/><span>第 {detail.latest_revision} 版</span><span>工艺：{label(detail.freshness)}</span><button className="button secondary small" disabled={!detail.editable?.raw} onClick={() => setEditor('raw')}>编辑原始菜谱</button><button className="button secondary small" disabled={!detail.editable?.refined} onClick={() => setEditor('refined')}>编辑细化菜谱</button><button className="button secondary small" onClick={onChanged}>重新查询</button></div>
    {detail.deleted && <p className="notice warning">此菜谱已逻辑删除，历史资产仍可阅读。请在菜谱列表恢复后再编辑。</p>}
    {!detail.recipe_id.startsWith('dish_') && <p className="notice warning">该历史编号不符合当前标准菜谱编号契约，仅能管理元数据与保留历史内容。如需编译，请作为新菜谱导入。</p>}
    {!detail.editable?.refined && <p className="muted">细化层缺失或来源记录不足时不能编辑，请通过原始菜谱重新编译。</p>}
    <div className="filter-bar"><label>分类<input value={category} onChange={e => setCategory(e.target.value)}/></label><label>管理标签<input value={tags} onChange={e => setTags(e.target.value)} placeholder="用顿号分隔"/></label><button disabled={busy || detail.deleted} className="button secondary" onClick={saveMetadata}>保存分类与标签</button></div>
    <p className="muted">编译器标签只读：{detail.layers?.canonical?.tags?.map(t => chinese(t.value)).join('、') || '暂无'}</p>
    {error && <p className="notice danger">{chinese(error, '操作失败，请重试。')}</p>}
    <div className="layer-tabs" role="tablist" aria-label="菜谱四层内容">{[['raw', '原始菜谱'], ['refined', '细化菜谱'], ['canonical', '标准菜谱'], ['process', '标准工艺']].map(([key, name]) => <button role="tab" aria-selected={layer === key} className={layer === key ? 'active' : ''} key={key} onClick={() => setLayer(key)}>{name}{detail.layers?.[key] == null ? ' · 缺失' : ''}</button>)}</div>
    <LayerDocument value={detail.layers?.[layer]} layer={layer} category={detail.metadata?.category}/>
    {layer === 'refined' && <RefineComparison raw={detail.layers?.raw} refined={detail.layers?.refined}/>}
    <button className="button secondary small" onClick={() => onDownload(`/api/recipes/${id}`, '菜谱四层内容')}>下载完整四层内容</button>
    {detail.reviews?.map(review => <button key={review.review_id} className="button secondary" onClick={() => onReview(review.review_id)}>前往审核 · {label(review.status)}</button>)}
    <details className="section-space"><summary onClick={loadVersions}>历史资产与版本记录</summary>{versions.map((v, i) => <div className="result-strip" key={i}><span>{label(v.category, label(v.kind, '业务资产'))} · 第 {v.revision} 版</span><Badge value={v.status}/><button className="button secondary small" onClick={() => onDownload(v.url, '历史资产')}>下载此版本</button></div>)}</details>
    <details className="section-space" open><summary>菜谱知识图谱</summary><LayeredRecipeGraph key={detail.recipe_id + ':' + detail.latest_revision} recipeId={detail.recipe_id}/></details>
    {editor && <RecipeEditorModal detail={detail} layer={editor} onClose={() => setEditor('')} onChanged={onChanged} onSelect={onSelect} onReview={onReview}/>}
  </Card>;
}

export function RecipeEditorModal({ detail, layer, onClose, onChanged, onSelect, onReview }) {
  const original = detail.layers[layer];
  const [mode, setMode] = useState(typeof original === 'string' ? 'text' : 'structured_json');
  const [content, setContent] = useState(typeof original === 'string' ? original : JSON.stringify(layer === 'refined' ? { name: original.name, ingredients: original.ingredients, steps: original.steps } : original, null, 2));
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [result, setResult] = useState(null);
  const abort = useRef(null);
  const openRecipe = id => { onClose(); onChanged(); onSelect(id); };
  const openReview = id => { onClose(); onReview(id); };
  useEffect(() => () => abort.current?.abort(), []);
  async function submit() {
    setError(''); let payload;
    try { const value = layer === 'refined' || mode === 'structured_json' ? JSON.parse(content) : content; payload = layer === 'refined' ? { refined: value } : { raw_content: value, input_type: mode }; }
    catch { setError('结构化内容语法不正确，请检查引号、逗号和括号。'); return; }
    if (!content.trim()) { setError('内容不能为空。'); return; }
    setBusy(true); abort.current = new AbortController();
    try { const output = await runJob(payload, { path: `/api/recipes/${encodeURIComponent(detail.recipe_id)}/${layer}`, signal: abort.current.signal }); setResult(output); }
    catch (e) { if (e.name !== 'AbortError') setError(e.message); } finally { setBusy(false); }
  }
  return <Modal title={label(layer)} className="recipe-editor-modal" busy={busy} onClose={() => { onClose(); if (result) onChanged(); }}><h2>{layer === 'raw' ? '编辑原始菜谱' : '编辑细化菜谱'}</h2><p>编号保持不变，成功后追加版本。审核失败会保存到人工审核队列。</p>{layer === 'raw' && <label>内容格式<select value={mode} onChange={e => setMode(e.target.value)}><option value="structured_json">结构化对象</option><option value="text">纯文本</option><option value="markdown">标记文本</option></select></label>}<label>菜谱内容<textarea className="review-json" value={content} onChange={e => setContent(e.target.value)} spellCheck="false"/></label>{error && <p className="notice danger">{chinese(error, '保存失败，请检查内容。')}</p>}<div className="form-actions"><button className="button secondary" disabled={busy} onClick={() => { onClose(); if (result) onChanged(); }}>关闭并刷新</button><button className="button primary" disabled={busy} onClick={submit}>{busy ? '编译处理中…' : '编译并保存新版本'}</button></div><Outcome result={result} onSelect={openRecipe} onReview={openReview}/></Modal>;
}

export function RecipeImportPanel({ onChanged = () => {}, onSelect, onReview }) {
  const [rows, setRows] = useState([]), [busy, setBusy] = useState(false);
  const controller = useRef(null), mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; controller.current?.abort(); }; }, []);
  async function importFiles(event) {
    const files = Array.from(event.target.files || []); event.target.value = ''; if (!files.length) return;
    controller.current = new AbortController(); setBusy(true); setRows(files.map(file => ({ name: file.name, status: 'queued' })));
    const update = (index, patch) => { if (mounted.current) setRows(old => old.map((row, i) => i === index ? { ...row, ...patch } : row)); };
    for (const [i, file] of files.entries()) {
      if (controller.current.signal.aborted) break;
      try {
        const ext = file.name.split('.').pop().toLowerCase();
        if (!['json', 'txt', 'md'].includes(ext) || file.size > 2 * 1024 * 1024) throw new Error('只支持两兆以内的结构化、纯文本和标记文本菜谱文件。');
        const text = await file.text(); let content = text;
        if (ext === 'json') {
          content = JSON.parse(text);
          if (typeof content.name !== 'string' || !Array.isArray(content.ingredients) || !Array.isArray(content.steps)) throw new Error('结构化文件必须有菜名、食材列表和步骤列表。');
        }
        update(i, { status: 'running' });
        const result = await runJob({ raw_content: content, input_type: ext === 'json' ? 'structured_json' : ext === 'md' ? 'markdown' : 'text', source_name: file.name }, { signal: controller.current.signal, onProgress: data => update(i, { stage: data.stage }) });
        update(i, { ...result });
      } catch (e) { if (e.name === 'AbortError') break; update(i, { status: 'failed', message: e.message }); }
    }
    if (mounted.current) { setBusy(false); onChanged(); }
  }
  return <Card className="section-space" title="批量导入并编译" description="支持结构化文件、纯文本、标记文本。每份文件最多两兆，按顺序处理，失败不会阻止后续文件。"><p>{recipeCompileSteps}</p><input aria-label="选择批量菜谱文件" type="file" multiple accept=".json,.txt,.md" disabled={busy} onChange={importFiles}/>{busy && <p role="status">逐份处理菜谱中，离开页面将停止等待，不会取消已开始的后端任务。</p>}<p>成功 {rows.filter(r => ['HIT', 'MISS', 'ok'].includes(r.status)).length}，待审核 {rows.filter(r => r.status === 'pending_review').length}，冲突 {rows.filter(r => r.status === 'duplicate_conflict').length}，失败 {rows.filter(r => r.status === 'failed').length}</p>{rows.length > 0 && <div className="table-scroll"><table className="import-table"><thead><tr><th>文件</th><th>状态</th><th>结果与原因</th></tr></thead><tbody>{rows.map((row, i) => <tr key={i}><td>{row.name}</td><td><Badge value={row.status}/>{row.stage && recipeCompileStep(row.stage)}</td><td><Outcome result={row} onSelect={onSelect} onReview={onReview}/></td></tr>)}</tbody></table></div>}</Card>;
}
