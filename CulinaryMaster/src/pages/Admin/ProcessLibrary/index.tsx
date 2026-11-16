import { useEffect, useMemo, useRef, useState } from 'react';
import { Archive, ArrowLeft, Download, FileCog, GitBranch, History, Send, Trash2 } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, SearchBox, SectionTitle } from '../../../components/UI';
import { ConfirmDialog } from '../../../components/ConfirmDialog';
import { loadRecipes } from '../../../services/recipeStore';
import { DEVICE_TYPE_LABELS, loadDevices } from '../../../services/deviceStore';
import { loadProcesses, saveProcesses, updateProcessStatus, type StoredProcessFile } from '../../../services/processStore';
import { simulationRefreshEvent } from '../../../services/simulation/simulationEventBus';
import { expandGraphNode, getGraphDishes, type GraphElement } from '../../../services/cookingProcessApi';
import { graphCounts, pipelineRecipes } from '../../../mock/pipeline';
import { buildStandardProcessFile } from '../../PagesPipeline';
import { collapseGraphBranch, filterProcessGraphEdges, filterProcessGraphNodes, mergeGraphEdges, mergeGraphNodes, type GraphExpansionRecord } from '../../../services/graphDisplay';
import '../../../styles/external-graph.css';
import { MideaWorkflowViewer } from '../../../components/Processing/MideaWorkflowViewer';

const statusLabels: Record<StoredProcessFile['status'], string> = { draft: '草稿', review: '待审核', failed: '流水线失败', generated: '已生成', published: '已发布', archived: '已归档' };
export function StandardProcessLibrary() {
  const [files, setFiles] = useState(loadProcesses);
  const [recipes, setRecipes] = useState(loadRecipes);
  const [devices, setDevices] = useState(loadDevices);
  const [selectedId, setSelectedId] = useState('');
  const [query, setQuery] = useState('');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [deleteDialog, setDeleteDialog] = useState<StoredProcessFile | null>(null);
  const selected = files.find(file => file.id === selectedId);
  const recipeName = (file: StoredProcessFile) => recipes.find(recipe => recipe.id === file.recipeId)?.name ?? '历史菜谱（已删除）';
  const deviceName = (file: StoredProcessFile) => devices.find(device => device.id === file.deviceId)?.name ?? '历史设备（已删除）';
  useEffect(() => {
    const refresh = () => { setFiles(loadProcesses()); setRecipes(loadRecipes()); setDevices(loadDevices()); };
    window.addEventListener(simulationRefreshEvent, refresh);
    window.addEventListener('focus', refresh); window.addEventListener('storage', refresh);
    return () => { window.removeEventListener(simulationRefreshEvent, refresh); window.removeEventListener('focus', refresh); window.removeEventListener('storage', refresh); };
  }, []);
  const download = (file: StoredProcessFile) => {
    const recipe = recipes.find(item => item.id === file.recipeId);
    const sample = file.source === 'sample' && recipe?.sourceName ? pipelineRecipes[recipe.sourceName] : undefined;
    const summary = sample ? buildStandardProcessFile(sample.graph) : file.steps.map((step, index) => `${index + 1}. ${step.name}`).join('\n');
    const blob = new Blob([`${summary}\n\n----- 设备执行文件 -----\n${file.commands.join('\n')}`], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const extension = file.deviceType === 'robot' ? 'txt' : 'json';
    const link = document.createElement('a'); link.href = url; link.download = `${recipeName(file)}-${file.version}-${file.deviceType}.${extension}`; link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const remove = (file: StoredProcessFile) => setDeleteDialog(file);
  const confirmRemove = () => {
    if (!deleteDialog) return;
    setError('');
    try {
      const next = loadProcesses().filter(item => item.id !== deleteDialog.id);
      saveProcesses(next); setFiles(next); setSelectedId(''); setNotice('工艺文件已从当前浏览器删除；历史任务快照保留。');
    } catch { setError('删除未完成，请检查浏览器本地存储权限或剩余空间。'); }
    setDeleteDialog(null);
  };
  const transition = (file: StoredProcessFile, status: StoredProcessFile['status']) => {
    const updated = updateProcessStatus(file.id, status);
    if (!updated) { setError('工艺状态更新失败，请刷新后重试。'); return; }
    setFiles(current => current.map(item => item.id === updated.id ? updated : item));
    setNotice(status === 'published' ? '工艺文件已发布，可进入执行中心。' : '工艺文件已归档。');
  };
  const versions = selected ? files.filter(file => file.recipeId === selected.recipeId && file.deviceId === selected.deviceId).sort((a, b) => b.createdAt.localeCompare(a.createdAt)) : [];
  const filtered = files.filter(file => `${recipeName(file)} ${deviceName(file)} ${file.id} ${file.version}`.toLowerCase().includes(query.trim().toLowerCase()));
  return <>
    <PageHeader eyebrow="PROCESS LIBRARY" title="工艺文件库" description="统一管理菜谱与设备关联的工艺版本，查看步骤、下载文件并维护状态。" action={<Badge tone="blue">{files.length} 个工艺文件</Badge>} />
    {notice && <p className="recipe-library-notice" role="status">{notice}</p>}
    {error && <p className="execution-task-error" role="alert">{error}</p>}
    {selected ? <>
      <div className="process-detail-back"><button onClick={() => setSelectedId('')}><ArrowLeft size={15} /> 返回工艺文件库</button></div>
      <div className="process-detail-meta"><div><span>来源菜谱</span><strong>{recipeName(selected)}</strong></div><div><span>关联设备</span><strong>{deviceName(selected)} · {DEVICE_TYPE_LABELS[selected.deviceType]}</strong></div><div><span>工艺版本</span><strong>{selected.version}</strong></div><div><span>当前状态</span><strong>{statusLabels[selected.status]}</strong></div></div>
      <div className="process-detail-actions"><Button variant="secondary" icon={Download} onClick={() => download(selected)} disabled={!selected.commands.length && !selected.steps.length}>下载工艺文件</Button>{selected.status === 'generated' && <Button icon={Send} onClick={() => transition(selected, 'published')}>发布版本</Button>}{selected.status === 'published' && <Button variant="secondary" icon={Archive} onClick={() => transition(selected, 'archived')}>归档版本</Button>}<Button variant="danger" icon={Trash2} onClick={() => remove(selected)}>删除文件</Button></div>
      {selected.status === 'review' && <p className="dynamic-graph-state">流水线正在等待人工审核。{selected.reviewIssues?.length ? ` ${selected.reviewIssues.join('；')}` : ''}</p>}
      {selected.status === 'failed' && <p className="dynamic-graph-state error">流水线失败：{selected.pipelineError ?? '未提供错误详情'}{selected.pipelineStage ? `（阶段：${selected.pipelineStage}）` : ''}</p>}
      <ProcessGraphCard file={selected} recipe={recipes.find(recipe => recipe.id === selected.recipeId)} />
      <Card className="process-version-card"><SectionTitle title="版本管理" hint="同一菜谱与设备的历史工艺版本" action={<History size={16} />} /><div className="process-version-list">{versions.map(version => <div key={version.id} className={version.id === selected.id ? 'active' : ''}><span><strong>{version.version}</strong><small>{new Date(version.createdAt).toLocaleString('zh-CN')} · {version.steps.length} 步</small></span><Badge tone={version.status === 'published' ? 'success' : version.status === 'failed' ? 'danger' : 'neutral'}>{statusLabels[version.status]}</Badge><button type="button" onClick={() => setSelectedId(version.id)}>加载版本</button></div>)}</div></Card>
      <div className="process-detail-grid"><Card><SectionTitle title="工艺步骤" hint={`${selected.steps.length} 个步骤 · ${selected.source === 'sample' ? '预置样本' : '本地工艺'}`} /><div className="process-refined-list">{selected.steps.map((step, index) => <div key={step.id}><b>{String(index + 1).padStart(2, '0')}</b><span>{step.name}</span></div>)}</div></Card>
        {selected.deviceType === 'steam_roast' ? <>
          <MideaWorkflowViewer title="美的微蒸烤工作流" steps={selected.workflowSteps ?? []} warnings={selected.mideaWarnings ?? []} onDownload={() => download(selected)} />
          <Card><SectionTitle title="设备执行文件" hint="微蒸烤设备预览原文；不向设备发送指令" /><pre className="process-content-code">{selected.commands.length ? selected.commands.join('\n') : '当前工艺文件未保存微蒸烤设备执行内容。'}</pre><p className="workspace-note">文件编号：{selected.id} · 创建于 {new Date(selected.createdAt).toLocaleString('zh-CN')}</p></Card>
        </> : <Card><SectionTitle title="设备执行文件" hint="保留人工核对警告与忽略说明；不向设备发送指令" /><pre className="process-content-code">{selected.commands.join('\n')}</pre><p className="workspace-note">文件编号：{selected.id} · 创建于 {new Date(selected.createdAt).toLocaleString('zh-CN')}</p></Card>}</div>
    </> : <>
      <div className="process-library-toolbar"><div><strong>工艺文件列表</strong><span>预置样本、本地与外部流水线文件共用此库；只有已生成/已发布文件可创建执行任务</span></div><SearchBox value={query} onChange={setQuery} placeholder="搜索菜谱、设备或工艺文件" /></div>
      <Card className="process-library-table-card"><div className="process-library-table"><div className="process-library-row process-library-head"><span>文件编号</span><span>菜谱</span><span>设备</span><span>版本</span><span>创建时间</span><span>状态</span><span>操作</span></div>{filtered.map(file => <div className="process-library-row" key={file.id}><span className="process-file-name"><strong><FileCog size={14} /> {file.id}</strong><small>{file.source === 'sample' ? '预置样本' : file.source === 'external' ? '外部流水线' : '本地工艺'} · {file.steps.length} 步</small></span><span>{recipeName(file)}</span><span>{deviceName(file)}<small>{DEVICE_TYPE_LABELS[file.deviceType]}</small></span><span>{file.version}</span><span>{new Date(file.createdAt).toLocaleDateString('zh-CN')}</span><span><Badge tone={file.status === 'generated' || file.status === 'published' ? 'success' : file.status === 'failed' ? 'danger' : file.status === 'review' ? 'warning' : 'neutral'}>{statusLabels[file.status]}</Badge></span><span className="process-row-actions"><button onClick={() => setSelectedId(file.id)}>查看</button>{(file.commands.length || file.steps.length) > 0 && <button onClick={() => download(file)}>下载</button>}<button onClick={() => remove(file)}>删除</button></span></div>)}</div>{!filtered.length && <EmptyState text="暂无匹配工艺，可在烹饪大师复刻提交精细化菜谱到外部流水线。" />}</Card>
    </>}
    <ConfirmDialog open={Boolean(deleteDialog)} title="删除工艺文件" message={deleteDialog ? `确定删除「${recipeName(deleteDialog)} · ${deleteDialog.version}」工艺文件？已创建任务的历史快照会保留。` : ''} confirmText="删除" onConfirm={confirmRemove} onCancel={() => setDeleteDialog(null)} variant="danger" />
  </>;
}

// Keep the migrated route name while legacy callers can still use the old export.
export { StandardProcessLibrary as ProcessLibrary };

type GraphNode = { id: string; label: string; kind: 'dish' | 'tag' | 'phase' | 'abstract' | 'step'; layer: number };
type GraphEdge = { source: string; target: string; relation: '层级' | '下一步' };

function ProcessGraphCard({ file, recipe }: { file: StoredProcessFile; recipe?: { sourceName?: string; name: string } }) {
  const graph = file.source === 'sample' && recipe?.sourceName ? pipelineRecipes[recipe.sourceName]?.graph : undefined;
  const graphDishId = file.externalDishId ?? String(graph?.dish?.dish_id ?? '');
  return <Card className="process-content-card process-graph-card">
    <div className="process-card-heading"><div><span className="home-section-kicker">COOKING GRAPH</span><h2>烹饪流程图谱</h2></div><Badge tone={graphDishId ? 'blue' : 'neutral'}>{graphDishId ? 'L0-L4' : '暂无图谱'}</Badge></div>
    {graphDishId ? <DynamicProcessGraph dishId={graphDishId} /> : <p className="workspace-note">该工艺尚未关联外部图谱 ID。生成外部工艺并导入图谱后，这里会显示可逐层展开的动态图谱。</p>}
  </Card>;
}

type DynamicGraphNode = GraphElement['data'] & { id: string };
type DynamicGraphEdge = GraphElement['data'] & { source?: string; target?: string };

function mapVisibleGraphNodes(nodes: GraphElement[]) {
  const mapped = nodes
    .map(node => ({ ...node.data, id: String(node.data.id ?? '') }))
    .filter(node => node.id);
  return filterProcessGraphNodes(mapped);
}

function mapVisibleGraphEdges(edges: GraphElement[], knownNodes: DynamicGraphNode[]) {
  const mapped = edges
    .map(edge => ({ ...edge.data, relation: edge.data.relation ?? edge.data.label }))
    .filter(edge => edge.source && edge.target);
  return filterProcessGraphEdges(mapped, knownNodes);
}

function DynamicProcessGraph({ dishId }: { dishId: string }) {
  const [nodes, setNodes] = useState<DynamicGraphNode[]>([]);
  const [edges, setEdges] = useState<DynamicGraphEdge[]>([]);
  const [expanded, setExpanded] = useState<string[]>([]);
  const [expansionCache, setExpansionCache] = useState<Record<string, GraphExpansionRecord<DynamicGraphNode, DynamicGraphEdge>>>({});
  const [loading, setLoading] = useState(true);
  const [expanding, setExpanding] = useState('');
  const [error, setError] = useState('');
  const graphGeneration = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    const generation = ++graphGeneration.current;
    setLoading(true); setError(''); setNodes([]); setEdges([]); setExpanded([]); setExpansionCache({});
    getGraphDishes(dishId, controller.signal).then(result => {
      if (generation !== graphGeneration.current) return;
      const initialNodes = mapVisibleGraphNodes(result.nodes);
      setNodes(initialNodes);
      setEdges(mapVisibleGraphEdges(result.edges, initialNodes));
    }).catch(cause => {
      if ((cause as Error)?.name !== 'AbortError' && generation === graphGeneration.current) setError(cause instanceof Error ? cause.message : '动态图谱加载失败');
    }).finally(() => { if (generation === graphGeneration.current) setLoading(false); });
    return () => { controller.abort(); graphGeneration.current += 1; };
  }, [dishId]);

  const collapse = (nodeId: string) => {
    const collapsed = collapseGraphBranch(nodeId, nodes, edges, expanded, expansionCache);
    setNodes(collapsed.nodes);
    setEdges(collapsed.edges);
    setExpanded(collapsed.expanded);
    setError('');
  };

  const expand = async (nodeId: string) => {
    if (expanding) return;
    if (expanded.includes(nodeId)) {
      collapse(nodeId);
      return;
    }
    const cached = expansionCache[nodeId];
    if (cached) {
      setNodes(current => mergeGraphNodes(current, cached.nodes));
      setEdges(current => mergeGraphEdges(current, cached.edges));
      setExpanded(current => [...current, nodeId]);
      return;
    }
    const generation = graphGeneration.current;
    setExpanding(nodeId); setError('');
    try {
      const result = await expandGraphNode(nodeId);
      if (generation !== graphGeneration.current) return;
      const visibleNodes = mapVisibleGraphNodes(result.nodes);
      const visibleEdges = mapVisibleGraphEdges(result.edges, [...nodes, ...visibleNodes]);
      const childIds = visibleEdges.filter(edge => String(edge.source ?? '') === nodeId).map(edge => String(edge.target));
      const record: GraphExpansionRecord<DynamicGraphNode, DynamicGraphEdge> = { nodes: visibleNodes, edges: visibleEdges, childIds };
      setExpansionCache(current => ({ ...current, [nodeId]: record }));
      setNodes(current => mergeGraphNodes(current, visibleNodes));
      setEdges(current => mergeGraphEdges(current, visibleEdges));
      setExpanded(current => [...current, nodeId]);
    } catch (cause) {
      if (generation === graphGeneration.current) setError(cause instanceof Error ? cause.message : '节点展开失败');
    } finally {
      if (generation === graphGeneration.current) setExpanding('');
    }
  };

  const layout = useMemo(() => {
    const baseOrder = ['L0', 'L1', 'L2', 'L3', 'L4'];
    const groups = new Map<string, DynamicGraphNode[]>();
    nodes.forEach(node => { const layer = String(node.layer ?? 'L0'); groups.set(layer, [...(groups.get(layer) ?? []), node]); });
    const order = [...baseOrder, ...Array.from(groups.keys()).filter(layer => !baseOrder.includes(layer))];
    const width = 930; const nodeWidth = 168; const nodeHeight = 48; const gap = 14; const left = 128;
    const positions = new Map<string, { x: number; y: number }>();
    const rows: Array<{ layer: string; y: number }> = [];
    let cursorY = 20;
    order.filter(layer => groups.has(layer)).forEach(layer => {
      const items = groups.get(layer) ?? [];
      const columns = Math.min(items.length, 5);
      const rowWidth = columns * nodeWidth + Math.max(0, columns - 1) * gap;
      const start = left + Math.max(0, (width - left - 24 - rowWidth) / 2);
      rows.push({ layer, y: cursorY });
      items.forEach((node, itemIndex) => positions.set(node.id, { x: start + (itemIndex % 5) * (nodeWidth + gap), y: cursorY + Math.floor(itemIndex / 5) * 60 }));
      cursorY += Math.max(1, Math.ceil(items.length / 5)) * 60 + 30;
    });
    const height = Math.max(180, cursorY);
    return { positions, width, height, nodeWidth, nodeHeight, rows };
  }, [nodes]);

  if (loading) return <div className="dynamic-graph-state">正在从图数据库读取动态图谱…</div>;
  if (error && !nodes.length) return <div className="dynamic-graph-state error">{error}<small>图谱服务未启动、数据库无该菜品，或当前工艺尚未完成图谱导入。</small></div>;
  if (!nodes.length) return <div className="dynamic-graph-state">该菜品暂无可展示的图谱节点。</div>;
  return <div className="dynamic-process-graph"><div className="dynamic-graph-toolbar"><span>图谱 ID <code>{dishId}</code></span><span>仅显示 L0-L4 · 点击节点展开，再次点击收回 · 已加载 {nodes.length} 个节点</span></div>{error && <p className="dynamic-graph-error">{error}</p>}<div className="dynamic-graph-viewport"><svg viewBox={`0 0 ${layout.width} ${layout.height}`} role="img" aria-label="可展开和收回的 L0-L4 烹饪动态图谱">
    <defs><marker id="dynamic-graph-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#9aaec7" /></marker></defs>
    {layout.rows.map(row => <g key={row.layer}><text className="dynamic-graph-layer" x="14" y={row.y + 27}>{row.layer}</text><line className="dynamic-graph-layer-line" x1="86" y1={row.y + 20} x2={layout.width - 16} y2={row.y + 20} /></g>)}
    {edges.map((edge, index) => { const from = layout.positions.get(String(edge.source)); const to = layout.positions.get(String(edge.target)); if (!from || !to) return null; const sx = from.x + layout.nodeWidth / 2; const sy = from.y + layout.nodeHeight; const tx = to.x + layout.nodeWidth / 2; const ty = to.y; return <path key={`${edge.source}-${edge.target}-${index}`} className="dynamic-graph-edge" d={`M${sx} ${sy} C${sx} ${(sy + ty) / 2}, ${tx} ${(sy + ty) / 2}, ${tx} ${ty}`} markerEnd="url(#dynamic-graph-arrow)" />; })}
    {nodes.map(node => { const position = layout.positions.get(node.id); if (!position) return null; const canExpand = ['dish', 'phase', 'abstract', 'step'].includes(String(node.type)); const isExpanded = expanded.includes(node.id); return <g key={node.id} transform={`translate(${position.x} ${position.y})`} className={`dynamic-graph-node ${canExpand ? 'expandable' : ''} ${isExpanded ? 'expanded' : ''}`} onClick={() => canExpand && expand(node.id)} role={canExpand ? 'button' : undefined} aria-expanded={canExpand ? isExpanded : undefined} tabIndex={canExpand ? 0 : undefined} onKeyDown={event => { if (canExpand && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); expand(node.id); } }}><rect width={layout.nodeWidth} height={layout.nodeHeight} rx="8" /><text className="dynamic-graph-node-type" x={layout.nodeWidth / 2} y="17">{node.type ?? node.layer}</text><text className="dynamic-graph-node-label" x={layout.nodeWidth / 2} y="36">{String(node.label ?? '').slice(0, 22)}</text>{canExpand && <text className="dynamic-graph-node-toggle" x={layout.nodeWidth - 12} y="17" textAnchor="middle">{isExpanded ? '−' : '+'}</text>}{expanding === node.id && <text x={layout.nodeWidth - 10} y="17" textAnchor="end" className="dynamic-graph-node-loading">…</text>}</g>; })}
  </svg></div></div>;
}

export function ProcessGraph({ graph, zoom = 1 }: { graph: any; zoom?: number }) {
  const { nodes, edges, width, height, layerY } = useMemo(() => buildProcessGraph(graph), [graph]);
  const nodeWidth = 132;
  const nodeHeight = 44;
  const positions = new Map(nodes.map(node => [node.id, node]));
  const shorten = (text: string, limit = 18) => text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
  const layerLabels = ['L0 菜品', 'L1 标签', 'L2 阶段', 'L3 抽象步骤', 'L4 具体步骤'];
  const scaledWidth = width * zoom;
  const scaledHeight = height * zoom;
  return <div className="knowledge-graph-viewport process-graph-viewport" style={{ overflowX: 'auto' }}><div className="process-graph-zoom-stage" style={{ width: scaledWidth, height: scaledHeight }}><svg className="knowledge-layered-svg" style={{ width: scaledWidth, minWidth: scaledWidth, height: scaledHeight }} viewBox={`0 0 ${width} ${height}`} role="img" aria-label="烹饪流程图谱">
    <defs><marker id="process-graph-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#91a5bf" /></marker><marker id="process-graph-next-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#2196f3" /></marker></defs>
    {layerY.map((top, index) => <g key={layerLabels[index]}><text className="kg-layer-label" x="12" y={top + 27}>{layerLabels[index]}</text><line className="kg-layer-line" x1="104" y1={top + 30} x2={width - 12} y2={top + 30} /></g>)}
    {edges.map(edge => { const source = positions.get(edge.source); const target = positions.get(edge.target); if (!source || !target) return null; const sx = source.x + nodeWidth / 2; const tx = target.x + nodeWidth / 2; if (edge.relation === '下一步') { const sy = source.y + nodeHeight / 2; const ty = target.y + nodeHeight / 2; const arch = Math.max(28, Math.abs(tx - sx) * .15); return <path key={`${edge.source}-${edge.target}`} className="kg-edge relation-下一步" d={`M ${sx} ${sy} C ${sx} ${sy - arch}, ${tx} ${ty - arch}, ${tx} ${ty}`} stroke="#2196f3" markerEnd="url(#process-graph-next-arrow)" />; } const sy = source.y + nodeHeight; const ty = target.y; const middle = sy + (ty - sy) / 2; return <path key={`${edge.source}-${edge.target}`} className="kg-edge" d={`M ${sx} ${sy} C ${sx} ${middle}, ${tx} ${middle}, ${tx} ${ty}`} stroke="#91a5bf" markerEnd="url(#process-graph-arrow)" />; })}
    {nodes.map(node => <g key={node.id} className={`kg-node kg-node-${node.kind}`} transform={`translate(${node.x} ${node.y})`}><rect width={nodeWidth} height={nodeHeight} rx="9" /><text className="kg-node-kicker" x={nodeWidth / 2} y="18">{node.kind.toUpperCase()}</text><text className="kg-node-label" x={nodeWidth / 2} y="38">{shorten(node.label)}</text></g>)}
  </svg></div></div>;
}

function buildProcessGraph(graph: any): { nodes: Array<GraphNode & { x: number; y: number }>; edges: GraphEdge[]; width: number; height: number; layerY: number[] } {
  const layers: GraphNode[][] = Array.from({ length: 5 }, () => []);
  const edges: GraphEdge[] = [];
  const dishId = String(graph.dish?.dish_id ?? 'dish');
  const dishNodeId = `dish:${dishId}`;
  layers[0].push({ id: dishNodeId, label: String(graph.dish?.name ?? dishId), kind: 'dish', layer: 0 });
  (graph.tags ?? []).forEach((tag: any, index: number) => { const id = `tag:${index}`; layers[1].push({ id, label: `${tag.dimension}:${tag.value}`, kind: 'tag', layer: 1 }); edges.push({ source: dishNodeId, target: id, relation: '层级' }); });
  (graph.phases ?? []).forEach((phase: any, phaseIndex: number) => {
    const phaseId = `phase:${phase.ord}`;
    layers[2].push({ id: phaseId, label: String(phase.name), kind: 'phase', layer: 2 });
    edges.push({ source: dishNodeId, target: phaseId, relation: '层级' });
    (graph.abstracts?.[String(phase.ord)] ?? []).forEach((abstract: any, abstractIndex: number) => {
      const abstractId = `${dishId}_ph${phase.ord}_ab${abstractIndex}`;
      const abstractNodeId = `abstract:${abstractId}`;
      layers[3].push({ id: abstractNodeId, label: String(abstract.name), kind: 'abstract', layer: 3 });
      edges.push({ source: phaseId, target: abstractNodeId, relation: '层级' });
      const steps = graph.steps?.[abstractId] ?? [];
      const stepIds = new Map<string, string>(steps.map((step: any): [string, string] => [String(step.step_id), `step:${abstractId}/${step.step_id}`]));
      steps.forEach((step: any) => { const stepId = `step:${abstractId}/${step.step_id}`; layers[4].push({ id: stepId, label: String(step.name), kind: 'step', layer: 4 }); edges.push({ source: abstractNodeId, target: stepId, relation: '层级' }); (step.depends_on ?? []).forEach((dependency: unknown) => { const source = stepIds.get(String(dependency)); if (source) edges.push({ source, target: stepId, relation: '下一步' }); }); });
    });
  });
  const gapX = 16; const gapY = 56; const maxPerRow = 6; const rail = 120; const contentWidth = maxPerRow * 132 + (maxPerRow - 1) * gapX; const width = rail + contentWidth + 24;
  const positioned: Array<GraphNode & { x: number; y: number }> = []; const layerY: number[] = []; let cursorY = 28;
  layers.forEach(layer => { layerY.push(cursorY); const rows = Math.max(1, Math.ceil(layer.length / maxPerRow)); for (let row = 0; row < rows; row += 1) { const rowNodes = layer.slice(row * maxPerRow, (row + 1) * maxPerRow); const rowWidth = rowNodes.length * 132 + Math.max(0, rowNodes.length - 1) * gapX; const startX = rail + (contentWidth - rowWidth) / 2; rowNodes.forEach((node, index) => positioned.push({ ...node, x: startX + index * (132 + gapX), y: cursorY + row * (44 + 12) })); } cursorY += rows * 56 + gapY; });
  return { nodes: positioned, edges, width, height: cursorY + 10, layerY };
}
