import React, { useEffect, useMemo, useState } from 'react';
import { api } from './api.js';
import { requestError } from './presentation.js';

const post = data => ({ method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) });
const layers = [
  ['raw', '原始菜谱'], ['refined', '精细化菜谱'], ['process', '标准工艺'], ['device', '设备工艺'], ['graphs', '知识图谱']
];
const pretty = value => JSON.stringify(value, null, 2);

function ProcessGraph({ graph, selectedId, onSelect }) {
  if (!graph?.nodes?.length) return <div className="kb-graph-empty">该版本没有可绘制的节点</div>;
  const width = 760, rowHeight = 74, height = Math.max(260, graph.nodes.length * rowHeight + 30);
  const positions = new Map(graph.nodes.map((node, index) => [node.id, { x: 380, y: 30 + index * rowHeight }]));
  return <div className="kb-svg-wrap"><svg className="kb-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={graph.type === 'standard' ? '标准工艺图谱' : '设备执行流程图'}>
    <defs><marker id="kb-arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L0,6 L7,3 z" fill="#8b9b91"/></marker></defs>
    {graph.edges.map((edge, index) => { const a = positions.get(edge.source), b = positions.get(edge.target); return a && b ? <path key={index} d={`M${a.x} ${a.y + 18} C${a.x + 150} ${a.y + 42}, ${b.x - 150} ${b.y - 42}, ${b.x} ${b.y - 18}`} className={edge.kind === 'depends_on' ? 'kb-edge depends' : 'kb-edge'} markerEnd="url(#kb-arrow)"/> : null; })}
    {graph.nodes.map(node => { const p = positions.get(node.id); return <g key={node.id} className={`kb-node ${selectedId === node.id ? 'selected' : ''} ${node.editable === false ? 'readonly' : ''}`} transform={`translate(${p.x - 250},${p.y - 18})`} onClick={() => onSelect(node)} tabIndex="0" role="button"><rect width="500" height="36" rx="9"/><text x="16" y="15" className="kb-node-level">{node.level || (node.editable ? 'CALL' : 'READ')}</text><text x="80" y="15" className="kb-node-label">{String(node.label).slice(0, 72)}</text><text x="16" y="30" className="kb-node-id">{node.id}</text></g>; })}
  </svg><div className="kb-legend"><span><i className="line-solid"/>包含/顺序</span><span><i className="line-dash"/>depends_on</span><span>点击节点查看属性</span></div></div>;
}

export function KnowledgeBase({ devices, onNavigate }) {
  const [layer, setLayer] = useState('raw'), [query, setQuery] = useState(''), [device, setDevice] = useState('');
  const [data, setData] = useState({ items: [], total: 0 }), [page, setPage] = useState(1), [loading, setLoading] = useState(false);
  const [error, setError] = useState(''), [selected, setSelected] = useState(null), [detail, setDetail] = useState(null);
  const [draft, setDraft] = useState(''), [saving, setSaving] = useState(false), [state, setState] = useState('current');
  const [graph, setGraph] = useState(null), [node, setNode] = useState(null), [createOpen, setCreateOpen] = useState(false), [createName, setCreateName] = useState(''), [createContent, setCreateContent] = useState(''), [createType, setCreateType] = useState('text');
  const pageSize = 12;
  async function load() {
    if (layer === 'graphs') return;
    setLoading(true); setError('');
    try { setData(await api(`/api/kb/records?layer=${layer}&q=${encodeURIComponent(query)}&device_id=${encodeURIComponent(device)}&state=${state}&page=${page}&page_size=${pageSize}`)); }
    catch (e) { setError(requestError(e)); } finally { setLoading(false); }
  }
  useEffect(() => { setSelected(null); setDetail(null); setPage(1); setGraph(null); }, [layer]);
  useEffect(() => { load(); }, [layer, page, state]);
  async function open(item) {
    setSelected(item); setNode(null); setError('');
    try { const value = await api('/api/kb/records/' + encodeURIComponent(item.key)); setDetail(value); setDraft(layer === 'raw' && typeof value.payload === 'string' ? value.payload : pretty(value.payload)); }
    catch (e) { setError(requestError(e)); }
  }
  async function openGraph(recipeId) {
    setError('');
    try { setGraph(await api('/api/kb/graphs/' + encodeURIComponent(recipeId))); }
    catch (e) { setError(requestError(e)); }
  }
  async function save() {
    if (!selected || !detail) return;
    setSaving(true); setError('');
    try {
      if (layer === 'raw' || layer === 'refined') {
        const body = layer === 'raw'
          ? { raw_content: typeof detail.payload === 'string' ? draft : JSON.parse(draft), input_type: typeof detail.payload === 'string' ? 'text' : 'structured_json', source_name: 'knowledge-base' }
          : (() => { const value = JSON.parse(draft); return { refined: { name: value.name, ingredients: value.ingredients, steps: value.steps }, input_type: 'structured_json', source_name: 'knowledge-base' }; })();
        await api(`/api/recipes/${encodeURIComponent(selected.recipe_id)}/${layer}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
        setError('已提交异步保存任务，请到菜谱详情查看进度。');
        return;
      }
      const value = JSON.parse(draft);
      let selector = {}, changes = {};
      if (layer === 'process') {
        const fid = node?.id;
        if (!fid) throw new Error('请先点击标准工艺节点');
        selector = { function_id: fid }; changes = { description: node.params?.description || '' };
      } else if (layer === 'device') {
        if (!node || node.editable === false) throw new Error('该设备节点只读');
        selector = { index: node.index }; changes = { value: node.raw };
      } else throw new Error('该层使用专用菜谱维护接口');
      await api('/api/kb/records/' + encodeURIComponent(selected.key), { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ base_revision: selected.revision, selector, changes, reason: '知识库管理页面编辑' }) });
      await load(); setError('');
      const saved = await api(`/api/kb/records?layer=${layer}&recipe_id=${encodeURIComponent(selected.recipe_id)}&device_id=${encodeURIComponent(selected.device_id || '')}&page_size=100`);
      const fresh = saved.items.find(item => item.asset_id === selected.asset_id && item.revision === (saved.items.find(x => x.revision > selected.revision)?.revision || Math.max(...saved.items.map(x => x.revision))));
      if (fresh) await open(fresh); else setError('保存成功，但未找到新修订，请刷新列表。');
    } catch (e) { setError(e instanceof SyntaxError ? 'JSON 格式不正确' : requestError(e)); } finally { setSaving(false); }
  }
  async function archive() {
    if (!selected || !confirm(`确定归档“${selected.name}”的当前版本吗？历史文件会保留。`)) return;
    try { if (layer === 'raw') await api(`/api/recipes/${encodeURIComponent(selected.recipe_id)}/soft-delete`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ reason: '知识库管理页面整菜回收' }) }); else await api(`/api/kb/records/${encodeURIComponent(selected.key)}?base_revision=${selected.revision}&reason=${encodeURIComponent('知识库管理页面归档')}`, { method: 'DELETE' }); setSelected(null); setDetail(null); await load(); }
    catch (e) { setError(requestError(e)); }
  }
  async function restore() {
    if (!selected) return;
    try { if (layer === 'raw') await api(`/api/recipes/${encodeURIComponent(selected.recipe_id)}/restore`, { method: 'POST' }); else await api('/api/kb/records/' + encodeURIComponent(selected.key) + '/restore', post({})); await load(); await open(selected); }
    catch (e) { setError(requestError(e)); }
  }
  async function createRecipe() {
    if (!createName.trim() || !createContent.trim()) return setError('请填写菜名和原始内容');
    try {
      let rawContent = createContent, inputType = createType;
      if (createType === 'structured_json') rawContent = JSON.parse(createContent);
      const result = await api('/api/recipes', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ raw_content: rawContent, input_type: inputType, source_name: 'knowledge-base' }) });
      setCreateOpen(false); setCreateName(''); setCreateContent(''); await load(); if (result?.recipe_id) setError(`已创建 ${result.recipe_id}`);
    } catch (e) { setError(e instanceof SyntaxError ? 'JSON 格式不正确，草稿已保留' : requestError(e)); }
  }
  const totalPages = Math.max(1, Math.ceil((data.total || 0) / pageSize));
  const title = layers.find(x => x[0] === layer)?.[1];
  return <div className="kb-shell">
    <div className="kb-head"><div><span className="section-kicker">知识资产管理</span><h2>烹饪知识库</h2><p>统一查看菜谱、工艺、设备执行文件和图谱来源。查询不会触发生成。</p></div><button className="button secondary" onClick={() => onNavigate?.('recipes')}>返回菜谱库</button></div>
    <div className="kb-tabs">{layers.map(([key, name]) => <button key={key} className={layer === key ? 'active' : ''} onClick={() => setLayer(key)}>{name}</button>)}{layer === 'raw' && <button className="button primary small kb-create" onClick={() => setCreateOpen(true)}>新增原始菜谱</button>}</div>
    {createOpen && <div className="kb-create-panel"><h3>新增原始菜谱</h3><input value={createName} onChange={e => setCreateName(e.target.value)} placeholder="菜谱名称（可从文件名修改）"/><select value={createType} onChange={e => setCreateType(e.target.value)}><option value="text">TXT 原文</option><option value="markdown">Markdown</option><option value="structured_json">结构化 JSON</option></select><input type="file" accept=".txt,.md,.markdown,.json" onChange={async e => { const file = e.target.files?.[0]; if (!file) return; if (file.size > 2 * 1024 * 1024) return setError('文件超过 2 MiB，草稿未提交'); const text = await file.text(); setCreateContent(text); setCreateName(file.name.replace(/\.[^.]+$/, '')); setCreateType(file.name.toLowerCase().endsWith('.json') ? 'structured_json' : file.name.toLowerCase().endsWith('.md') || file.name.toLowerCase().endsWith('.markdown') ? 'markdown' : 'text'); }}/><textarea value={createContent} onChange={e => setCreateContent(e.target.value)} placeholder="粘贴原始内容或选择文件；提交由现有菜谱服务编译"/><div><button className="button primary small" onClick={createRecipe}>提交</button><button className="button secondary small" onClick={() => setCreateOpen(false)}>取消</button></div></div>}
    {layer !== 'graphs' ? <div className="kb-layout"><section className="kb-list"><div className="kb-filters"><input value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => e.key === 'Enter' && (setPage(1), load())} placeholder="搜索菜名、编号或资产 ID"/><select value={device} onChange={e => { setDevice(e.target.value); setPage(1); }}><option value="">全部设备</option>{Object.entries(devices?.devices || {}).map(([id, spec]) => <option key={id} value={id}>{spec.display_name}</option>)}</select><select value={state} onChange={e => setState(e.target.value)}><option value="current">当前记录</option><option value="archived">回收站</option><option value="all">全部版本</option></select><button className="button secondary small" onClick={() => { setPage(1); load(); }}>查询</button></div>
      {error && <div className="notice danger">{error}</div>}{loading ? <div className="kb-empty">正在读取真实资产…</div> : !data.items.length ? <div className="kb-empty">没有符合条件的记录</div> : <div className="kb-table"><div className="kb-row kb-th"><span>菜名</span><span>编号 / 设备</span><span>修订</span><span>状态</span><span>操作</span></div>{data.items.map(item => <button className={`kb-row ${selected?.key === item.key ? 'selected' : ''}`} key={item.key} onClick={() => open(item)}><span><b>{item.name}</b><small>{layers.find(([key]) => key === item.layer)?.[1]}</small></span><span>{item.display_name || item.recipe_id}</span><span>r{item.revision}</span><span>{item.archived ? '已归档' : item.revision_status}</span><span>查看</span></button>)}</div>}
      <div className="kb-pager"><button disabled={page <= 1} onClick={() => setPage(page - 1)}>上一页</button><span>{page} / {totalPages}　共 {data.total} 条</span><button disabled={page >= totalPages} onClick={() => setPage(page + 1)}>下一页</button></div></section>
      <aside className="kb-detail">{detail ? <><div className="kb-detail-head"><div><span className="section-kicker">{title}</span><h3>{detail.summary?.name}</h3><small>{detail.summary?.asset_id} · r{selected.revision}</small></div>{detail.archived ? <button className="button secondary small" onClick={restore}>恢复</button> : <button className="button danger small" onClick={archive}>归档</button>}</div>{error && <div className="notice danger">{error}</div>}{(layer === 'process' || layer === 'device') && detail.graph && <>{detail.summary?.display_name && <h3>{detail.summary.display_name}工艺图谱</h3>}<ProcessGraph graph={detail.graph} selectedId={node?.id} onSelect={setNode}/>{node && <div className="kb-node-editor"><b>节点属性</b><small>{node.id}</small><textarea value={layer === 'process' ? (node.params?.description || '') : (typeof node.raw === 'object' ? pretty(node.raw) : String(node.raw || ''))} readOnly={detail.archived || node.editable === false} onChange={e => { const value = e.target.value; if (layer === 'process') setNode({ ...node, params: { ...node.params, description: value } }); else { try { setNode({ ...node, raw: typeof node.raw === 'object' ? JSON.parse(value) : value }); } catch { setNode({ ...node, raw: value }); } } }}/><p>{node.editable === false ? '该节点来自注释或未知格式，只读。' : '修改后点击保存新修订；保存只写入允许字段。'}</p></div>}</>}<div className="kb-actions"><button className="button secondary small" onClick={() => setDraft(layer === 'raw' && typeof detail.payload === 'string' ? detail.payload : pretty(detail.payload))}>重置 JSON</button>{['raw', 'refined', 'process', 'device'].includes(layer) && !detail.archived && <button className="button primary small" disabled={saving} onClick={save}>{saving ? '保存中…' : '保存新修订'}</button>}</div><textarea className="kb-json" value={draft} onChange={e => setDraft(e.target.value)} readOnly={detail.archived}/><details><summary>历史修订（只读）</summary>{detail.history?.map(x => <div className="kb-history" key={x.revision}>r{x.revision} · {x.status} · {new Date(x.created_at).toLocaleString()}</div>)}</details><details><summary>来源与影响</summary><pre>{pretty(detail.sources || [])}</pre></details></> : <div className="kb-empty">选择一条记录查看详情、来源和历史</div>}</aside></div> : <section className="kb-graph-panel"><div className="kb-filters"><input placeholder="输入 recipe_id 查询图谱" onKeyDown={e => e.key === 'Enter' && openGraph(e.currentTarget.value.trim())}/></div>{graph ? <><h3>{graph.recipe_id}</h3><div className="kb-graph-cards"><article><b>旧版分层图</b><p>{graph.legacy.available ? `可用 · r${graph.legacy.revision}` : '缺失'}</p></article><article><b>V2 本地投影</b><p>{graph.v2.status} · {graph.v2.projections?.length || 0} 个投影</p></article><article><b>Neo4j</b><p>{graph.neo4j.instance_status}（{graph.neo4j.configured ? '已配置' : '未配置'}）</p></article></div><pre className="kb-json">{pretty(graph)}</pre></> : <div className="kb-empty">图谱查询只读取已有本地投影，不会自动生成内容</div>}</section>}
  </div>;
}
