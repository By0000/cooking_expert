import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Button, Empty, Space, Tooltip } from 'antd';
import { FullscreenOutlined, MinusOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { layoutGraph } from '../utils/graphs.js';

export default function GraphViewer({ graph, selected, onSelect, title = '工艺图谱' }) {
  const [zoom, setZoom] = useState(1), [offset, setOffset] = useState({ x: 0, y: 0 });
  const stage = useRef(null), drag = useRef(null), moved = useRef(false);
  const marker = 'arrow' + useId().replace(/[^a-z0-9]/gi, '');
  const layout = useMemo(() => layoutGraph(graph || { nodes: [], edges: [] }), [graph]);
  const reset = () => { setZoom(1); setOffset({ x: 0, y: 0 }); };
  useEffect(reset, [graph]);
  const clamp = n => Math.max(.2, Math.min(2.5, n));
  useEffect(() => {
    const element = stage.current;
    const wheel = e => { if (e.ctrlKey) { e.preventDefault(); setZoom(z => clamp(z - Math.sign(e.deltaY) * .1)); } };
    element?.addEventListener('wheel', wheel, { passive: false });
    return () => element?.removeEventListener('wheel', wheel);
  }, []);
  return <section className="graph-viewer" aria-label={title}>
    <div className="graph-toolbar"><Space size={4}><Tooltip title="缩小"><Button aria-label="缩小图谱" icon={<MinusOutlined/>} onClick={() => setZoom(z => clamp(z - .1))}/></Tooltip><span className="zoom-value">{Math.round(zoom * 100)}%</span><Button aria-label="放大图谱" icon={<PlusOutlined/>} onClick={() => setZoom(z => clamp(z + .1))}/><Button icon={<ReloadOutlined/>} onClick={reset}>复位</Button><Button icon={<FullscreenOutlined/>} onClick={() => { if (document.fullscreenElement) document.exitFullscreen(); else stage.current?.parentElement.requestFullscreen?.(); }}>全屏</Button></Space><span className="graph-hint">拖动平移 · Ctrl + 滚轮缩放</span></div>
    <div className="graph-canvas" ref={stage} onPointerDown={e => { if (e.button !== 0 || e.target.closest('[data-node]')) return; e.currentTarget.setPointerCapture(e.pointerId); moved.current = false; drag.current = { startX: e.clientX, startY: e.clientY, offsetX: offset.x, offsetY: offset.y }; }} onPointerMove={e => { if (!drag.current) return; moved.current = true; setOffset({ x: drag.current.offsetX + e.clientX - drag.current.startX, y: drag.current.offsetY + e.clientY - drag.current.startY }); }} onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}>
      {!graph?.nodes?.length ? <Empty description="当前版本没有可识别的图谱结构"/> : <svg style={{ width: layout.width * zoom, height: layout.height * zoom, transform: `translate(${offset.x}px,${offset.y}px)` }} viewBox={`0 0 ${layout.width} ${layout.height}`} role="img" aria-label={title}>
        <defs><marker id={marker} markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L0,6 L7,3 Z" fill="#8da3b0"/></marker></defs>
        {graph.edges.map((edge, i) => { const a = layout.positions.get(edge.source), b = layout.positions.get(edge.target); if (!a || !b) return null; const sameBand = a.y === b.y; const sx = a.x + 119, sy = a.y + 66, tx = b.x + 119, ty = b.y; const path = sameBand ? `M${a.x + 238},${a.y + 33} C${a.x + 270},${a.y + 33} ${b.x - 32},${b.y + 33} ${b.x},${b.y + 33}` : `M${sx},${sy} C${sx},${sy + 34} ${tx},${ty - 34} ${tx},${ty}`; return <g key={`${edge.source}-${edge.target}-${i}`} className="graph-edge"><path d={path} fill="none" stroke={edge.kind === 'dependency' ? '#c39749' : '#9eb0ba'} strokeWidth="1.4" strokeDasharray={['dependency', 'condition', 'binding'].includes(edge.kind) ? '5 4' : undefined} markerEnd={`url(#${marker})`}><title>{edge.label}</title></path></g>; })}
        {graph.nodes.map(node => { const p = layout.positions.get(node.id); return <g data-node={node.id} key={node.id} transform={`translate(${p.x},${p.y})`} className={`graph-node ${selected?.id === node.id ? 'selected' : ''}`} tabIndex={0} role="button" aria-label={node.label} onClick={() => onSelect(node)} onKeyDown={e => { if (['Enter', ' '].includes(e.key)) { e.preventDefault(); onSelect(node); } }}><title>{node.label}</title><rect width="238" height="66" rx="8"/><rect className="node-stripe" width="4" height="36" y="15" rx="2"/><text className="node-type" x="15" y="20">{node.type}</text><text className="node-label" x="15" y="44">{String(node.label || node.id).slice(0, 17)}{String(node.label || '').length > 17 ? '…' : ''}</text></g>; })}
      </svg>}
    </div>
    <div className="graph-footer"><span><i/>包含 / 文件顺序</span><span><i className="dashed"/>依赖 / 条件 / 绑定</span><b>{graph?.nodes?.length || 0} 节点 · {graph?.edges?.length || 0} 关系</b></div>
  </section>;
}
