import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Button, EmptyState, Modal } from './components.jsx';
import { hierarchyGraph, decodeLegacyGraph } from './graph-source.js';
import { api, postBody } from './api.js';
import { chinese, label, requestError } from './presentation.js';

const COLORS = {
  Tag: ['#fff8eb', '#c18b21'], Phase: ['#eaf1fb', '#4778b3'], Abstract: ['#f1eefb', '#7661ad'],
  Recipe: ['#e6f4ee', '#1f7a5a'], Ingredient: ['#edf5df', '#668044'], Action: ['#e4f1f7', '#3e7f9b'],
  Tool: ['#fff5cd', '#a18130'], State: ['#f0f1f3', '#7b8792'], Hyperedge: ['#e1f3ec', '#3e806a'], StandardFunction: ['#e8edf8', '#5e79a3'],
};
const TYPES = ['Recipe', 'Tag', 'Phase', 'Abstract', 'Hyperedge', 'Ingredient', 'Action', 'Tool', 'State', 'StandardFunction'];
const identity = node => JSON.stringify([node.label, node.key]);
const escapeXML = value => String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[char]));
export const graphDocument = data => data?.projection || data;

export function graphLayout(data, limit = 120) {
  const document = graphDocument(data) || {}, all = Array.isArray(document.nodes) ? document.nodes : [];
  const nodes = [...all].sort((a, b) => (TYPES.indexOf(a.label) - TYPES.indexOf(b.label)) || String(a.key).localeCompare(String(b.key))).slice(0, limit);
  const explicit = node => node.properties?.layer || node.properties?.level;
  const layered = nodes.length > 0 && all.every(node => /^L[0-4]$/.test(explicit(node) || ''));
  const groups = layered ? ['L0', 'L1', 'L2', 'L3', 'L4'].filter(level => nodes.some(node => explicit(node) === level)) : [...new Set(nodes.map(node => node.label))];
  const positions = new Map(), rows = groups.map(group => nodes.filter(node => (layered ? explicit(node) : node.label) === group));
  rows.forEach((group, col) => group.forEach((node, row) => positions.set(identity(node), { x: 38 + col * 220, y: 88 + row * 88, node })));
  const relationships = (document.relationships || []).filter(edge => positions.has(JSON.stringify(edge.from)) && positions.has(JSON.stringify(edge.to)));
  return { nodes, relationships, groups, rows, positions, layered, totalNodes: all.length, totalRelationships: (document.relationships || []).length,
    width: Math.max(650, groups.length * 220 + 40), height: Math.max(340, Math.max(0, ...rows.map(row => row.length)) * 88 + 110) };
}

function nodeName(node) {
  const props = node.properties || {};
  if (props.name) return chinese(props.name, label(node.label, '未命名实体'));
  if (props.step_id) return `具体步骤 ${String(props.step_id).replace(/^s/i, '')}`;
  return label(props.function_kind, label(node.label, '未命名实体'));
}

export function graphSVG(data, limit = 120, marker = 'graph-arrow') {
  const layout = graphLayout(data, limit), { width, height, positions } = layout;
  const headings = layout.groups.map((group, i) => `<text x="${38 + i * 220}" y="35" fill="#556b78" font-size="15" font-weight="700">${escapeXML(layout.layered ? `第 ${group.slice(1)} 层` : label(group, '其他实体'))}</text><path d="M${28 + i * 220},52 V${height - 20}" stroke="#dce5e6" stroke-dasharray="4 7"/>`).join('');
  const edges = layout.relationships.map(edge => {
    const from = positions.get(JSON.stringify(edge.from)), to = positions.get(JSON.stringify(edge.to));
    const sx = from.x + 170, sy = from.y + 24, tx = to.x, ty = to.y + 24;
    const path = from.x === to.x ? `M${sx},${sy} C${sx + 40},${sy} ${tx + 210},${ty} ${tx + 170},${ty}` : `M${sx},${sy} C${sx + 65},${sy} ${tx - 65},${ty} ${tx},${ty}`;
    return `<path d="${path}" fill="none" stroke="#a2b3bd" stroke-width="1.3" opacity=".65" marker-end="url(#${marker})"><title>${escapeXML(label(edge.type, '关联关系'))}</title></path>`;
  }).join('');
  const shapes = [...positions.values()].map(({ x, y, node }, index) => {
    const [fill, stroke] = COLORS[node.label] || ['#f4f6f7', '#83929d'], name = nodeName(node);
    return `<g data-node-index="${index}" tabindex="0" role="button" aria-label="${escapeXML(name)}" transform="translate(${x} ${y})"><title>${escapeXML(name)} · ${escapeXML(label(node.label, '实体'))}</title><rect width="170" height="54" rx="10" fill="${fill}" stroke="${stroke}"/><text x="12" y="22" fill="#203b45" font-size="13" font-weight="600">${escapeXML(name.length > 11 ? name.slice(0, 11) + '…' : name)}</text><text x="12" y="41" fill="${stroke}" font-size="10">${escapeXML(label(node.label, '实体'))}${node.properties?.level ? ` · 第 ${escapeXML(String(node.properties.level).slice(1))} 层` : ''}</text></g>`;
  }).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img"><title>菜谱知识关系图</title><rect width="100%" height="100%" fill="#fafcfb"/><defs><marker id="${marker}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10Z" fill="#8b9fa9"/></marker></defs><g font-family="Microsoft YaHei, sans-serif">${headings}${edges}${shapes}</g></svg>`;
}

export function GraphViewer({ svg, title = '菜谱知识关系图', onNodeSelect, downloadName }) {
  const [zoom, setZoom] = useState(1), [offset, setOffset] = useState({ x: 0, y: 0 }), [expanded, setExpanded] = useState(false);
  const stage = useRef(null), dragging = useRef(null);
  const moved = useRef(false);
  const clamp = value => Math.min(3, Math.max(.3, value));
  const reset = () => { setZoom(1); setOffset({ x: 0, y: 0 }); };
  useEffect(() => { reset(); }, [svg]);
  useEffect(() => {
    const element = stage.current;
    if (!element) return;
    const wheel = event => { event.preventDefault(); setZoom(value => clamp(value + (event.deltaY < 0 ? .1 : -.1))); };
    element.addEventListener('wheel', wheel, { passive: false });
    return () => element.removeEventListener('wheel', wheel);
  }, [expanded, svg]);
  function download() {
    if (!svg) return;
    const url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml;charset=utf-8' }));
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = downloadName || `${title.replace(/[\\/:*?"<>|]/g, '_')}.svg`; anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const toolbar = <div className="graph-tools"><Button variant="secondary small" icon="minus" aria-label="缩小图谱" onClick={() => setZoom(value => clamp(value - .1))} disabled={!svg}>缩小</Button><output aria-live="polite">{Math.round(zoom * 100)}%</output><Button variant="secondary small" icon="plus" aria-label="放大图谱" onClick={() => setZoom(value => clamp(value + .1))} disabled={!svg}>放大</Button><Button variant="secondary small" icon="refresh" onClick={reset}>复位</Button><Button variant="secondary small" icon="download" onClick={download} disabled={!svg}>下载矢量图</Button>{!expanded && <Button variant="secondary small" icon="expand" disabled={!svg} onClick={() => { reset(); setExpanded(true); }}>全屏查看</Button>}</div>;
  const canvas = <div className={`graph-stage ${expanded ? 'expanded' : ''}`} ref={stage} onPointerDown={event => { if (event.button !== 0) return; event.preventDefault(); if (!event.target.closest?.('[data-node-index]')) event.currentTarget.setPointerCapture?.(event.pointerId); moved.current = false; dragging.current = { x: event.clientX, y: event.clientY, ox: offset.x, oy: offset.y }; }} onPointerMove={event => { const drag = dragging.current; if (drag) { if (Math.abs(event.clientX - drag.x) + Math.abs(event.clientY - drag.y) > 5) moved.current = true; setOffset({ x: drag.ox + event.clientX - drag.x, y: drag.oy + event.clientY - drag.y }); } }} onPointerUp={() => { dragging.current = null; }} onPointerCancel={() => { dragging.current = null; }}>
    {svg ? <div className="graph-svg-content" style={{ transform: `translate(${offset.x}px, ${offset.y}px) scale(${zoom})` }} onClick={event => { const node = event.target.closest?.('[data-node-index]'); if (node && !moved.current) onNodeSelect?.(Number(node.dataset.nodeIndex)); }} onKeyDown={event => { const node = event.target.closest?.('[data-node-index]'); if (node && ['Enter', ' '].includes(event.key)) { event.preventDefault(); onNodeSelect?.(Number(node.dataset.nodeIndex)); } }} dangerouslySetInnerHTML={{ __html: svg }}/> : <EmptyState title="该菜谱暂无图谱投影" text="仅展示真实返回的节点与关系。"/>}
  </div>;
  return <section className="graph-viewer" aria-label={title}>{!expanded && <>{toolbar}{canvas}</>}<p className="graph-hint">滚轮缩放 · 按住拖拽平移 · 复位恢复初始视角</p>{expanded && <Modal title={title} onClose={() => { dragging.current = null; setExpanded(false); }} className="graph-fullscreen" footer="按退出键或点击遮罩关闭">{toolbar}{canvas}</Modal>}</section>;
}

export function LayerGraph({ data, title = '菜谱知识关系图', limit = 120 }) {
  const [selectedNode, setSelectedNode] = useState(null);
  useEffect(() => setSelectedNode(null), [data]);
  const marker = 'graph-' + useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const document = graphDocument(data), layout = useMemo(() => graphLayout(document, limit), [document, limit]);
  const svg = useMemo(() => layout.nodes.length ? graphSVG(document, limit, marker) : '', [document, limit, marker]);
  if (!document) return <EmptyState title="该菜谱暂无图谱投影" text="选择已保存菜谱后读取本地图谱。"/>;
  return <div className="layer-graph"><p className="muted">{layout.layered ? '按接口明确提供的层级展示。' : '通用关系图：按真实实体类型分组，不推断完整层级。'} · {layout.totalNodes} 个节点 · {layout.totalRelationships} 条关系</p>{layout.nodes.length < layout.totalNodes && <p className="notice warning">节点过多，图中仅展示前 {layout.nodes.length} 个节点及它们之间的 {layout.relationships.length} 条关系；共 {layout.totalNodes} 个节点、{layout.totalRelationships} 条关系。完整原文可在明细中查看。</p>}<div className="graph-legend">{layout.groups.map(group => <span key={group}><i style={{ background: COLORS[group]?.[1] || '#6c8494' }}/>{label(group, `第 ${group.slice(1)} 层`)}</span>)}</div><GraphViewer svg={svg} title={title} onNodeSelect={index => setSelectedNode(layout.nodes[index])}/>{selectedNode && <div className="graph-node-detail"><strong>{nodeName(selectedNode)}</strong><Button variant="secondary small" onClick={() => setSelectedNode(null)}>关闭详情</Button><pre className="raw-text literal-data">{JSON.stringify(selectedNode, null, 2)}</pre></div>}
    <details className="graph-records"><summary>节点与关系明细</summary><div className="table-scroll"><table><thead><tr><th>类型</th><th>名称或说明</th><th>明确层级</th></tr></thead><tbody>{layout.nodes.map((node, i) => <tr key={identity(node)}><td>{label(node.label)}</td><td>{nodeName(node)}</td><td>{node.properties?.level ? `第 ${String(node.properties.level).slice(1)} 层` : '未声明'}</td></tr>)}</tbody></table></div><div className="table-scroll"><table><thead><tr><th>来源</th><th>关系</th><th>目标</th><th>角色</th></tr></thead><tbody>{layout.relationships.map((rel, i) => <tr key={i}><td>{nodeName(layout.positions.get(JSON.stringify(rel.from)).node)}</td><td>{label(rel.type, '关联')}</td><td>{nodeName(layout.positions.get(JSON.stringify(rel.to)).node)}</td><td>{label(rel.properties?.role, '未声明')}</td></tr>)}</tbody></table></div><details><summary>完整图谱原始数据</summary><pre className="raw-text literal-data">{JSON.stringify(document, null, 2)}</pre></details></details>
  </div>;
}

export function RecipeGraphPanel({ recipeId }) {
  const [data, setData] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const request = useRef(0);
  useEffect(() => {
    const controller = new AbortController(), current = ++request.current;
    setData(null); setError(''); setBusy(false);
    api(`/api/recipes/${encodeURIComponent(recipeId)}/graph`, { signal: controller.signal }).then(value => { if (current === request.current) setData(value); }).catch(e => { if (e.name !== 'AbortError' && current === request.current) setError(requestError(e)); });
    return () => { controller.abort(); request.current++; };
  }, [recipeId]);
  async function update() {
    const current = request.current; setBusy(true); setError('');
    try { const value = await api(`/api/recipes/${encodeURIComponent(recipeId)}/graph/project`, postBody({})); if (current === request.current) setData(value); }
    catch (e) { if (current === request.current) setError(requestError(e)); } finally { if (current === request.current) setBusy(false); }
  }
  return <details className="section-space recipe-graph-panel" open><summary>菜谱知识图谱</summary>{error && <p className="notice danger">{error}</p>}{data?.status === 'legacy' && <p className="notice warning">历史资产未生成当前投影，原图谱可在历史版本中查看。</p>}<RecipeGraphSources key={recipeId} recipeId={recipeId} projection={data}/></details>;
}

export function RecipeGraphSources({ recipeId, projection, canonical }) {
  const [sources, setSources] = useState([]), [selected, setSelected] = useState('current'), [original, setOriginal] = useState(null), [error, setError] = useState(''), [loading, setLoading] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api(`/api/recipes/${encodeURIComponent(recipeId)}/assets`, { signal: controller.signal }).then(value => setSources((value.versions || []).filter(v => v.status === 'legacy' && ['graph', 'structured_graph'].includes(v.category)))).catch(e => { if (e.name !== 'AbortError') setError(requestError(e)); });
    return () => controller.abort();
  }, [recipeId]);
  useEffect(() => {
    setOriginal(null); setError(''); setLoading(false);
    const source = sources.find(item => item.url === selected);
    if (!source) return;
    const controller = new AbortController(); setLoading(true);
    api(source.url, { signal: controller.signal }).then(value => { if (!controller.signal.aborted) setOriginal(decodeLegacyGraph(value)); }).catch(e => { if (e.name !== 'AbortError') setError(requestError(e)); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [selected, sources]);
  const display = selected === 'hierarchy' ? hierarchyGraph(canonical) : selected === 'current' ? projection : hierarchyGraph(original);
  return <><div className="graph-source-selector"><label>图谱来源<select value={selected} onChange={event => setSelected(event.target.value)}><option value="current">当前版本本地图谱投影</option>{canonical && <option value="hierarchy">菜谱明确层级视图</option>}{sources.map((source, i) => <option key={source.url} value={source.url}>历史原图 {i + 1} · 第 {source.revision} 版 · {source.provenance?.metadata?.path?.split(/[\\/]/).slice(-1)[0] || '来源文件'}</option>)}</select></label></div>{selected !== 'current' && <p className="notice info">依据原始文件明确声明的菜谱、标签、阶段、抽象步骤和具体步骤绘图；仅作前端展示适配，不冒充 V2 GraphProjection，也不写入新图谱。</p>}{loading && <p role="status">正在读取历史原图…</p>}{error && <p className="notice danger">{error}</p>}{display ? <LayerGraph data={display}/> : !loading && <EmptyState title="暂无可展示的图谱结构" text="未发现可可靠解释的节点或层级，保留原始文件查询。"/>}{original && <details><summary>历史图谱原始内容</summary><pre className="raw-text literal-data">{JSON.stringify(original, null, 2)}</pre></details>}</>;
}
