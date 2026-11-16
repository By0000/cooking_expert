import { Download, Maximize2, Minus, Plus, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { MouseEvent as ReactMouseEvent } from 'react';
import { createPortal } from 'react-dom';

interface GraphViewerProps {
  svg?: string;
  dishName?: string;
  dishId?: string;
}

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

export function GraphViewer({ svg, dishName = 'recipe-graph', dishId }: GraphViewerProps) {
  const [zoom, setZoom] = useState(1);
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [lightboxZoom, setLightboxZoom] = useState(1);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const dragRef = useRef<{ x: number; y: number; ox: number; oy: number } | null>(null);
  const stageRef = useRef<HTMLDivElement | null>(null);
  const imageSrc = svg ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}` : '';

  const download = () => {
    if (!svg) return;
    const url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml;charset=utf-8' }));
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `${dishName.replace(/[\\/:*?"<>|]/g, '_')}-graph.svg`;
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  };

  const openLightbox = () => {
    if (!svg) return;
    setLightboxZoom(1);
    setOffset({ x: 0, y: 0 });
    setLightboxOpen(true);
  };

  useEffect(() => {
    if (!lightboxOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setLightboxOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [lightboxOpen]);

  // React 的 onWheel 是 passive 监听，必须用原生非 passive 监听才能 preventDefault
  useEffect(() => {
    if (!lightboxOpen) return;
    const node = stageRef.current;
    if (!node) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      setLightboxZoom(value => clamp(value + (event.deltaY < 0 ? 0.1 : -0.1), 0.5, 5));
    };
    node.addEventListener('wheel', onWheel, { passive: false });
    return () => node.removeEventListener('wheel', onWheel);
  }, [lightboxOpen]);

  const startDrag = (event: ReactMouseEvent<HTMLDivElement>) => {
    if (event.button !== 0) return;
    dragRef.current = { x: event.clientX, y: event.clientY, ox: offset.x, oy: offset.y };
    event.currentTarget.classList.add('is-dragging');
  };
  const moveDrag = (event: ReactMouseEvent<HTMLDivElement>) => {
    const drag = dragRef.current;
    if (!drag) return;
    setOffset({ x: drag.ox + event.clientX - drag.x, y: drag.oy + event.clientY - drag.y });
  };
  const endDrag = (event: ReactMouseEvent<HTMLDivElement>) => {
    dragRef.current = null;
    event.currentTarget.classList.remove('is-dragging');
  };

  return <section className="processing-viewer processing-graph-viewer">
    <header>
      <div><span>KNOWLEDGE GRAPH</span><h2>{dishName}</h2>{dishId && <small>Graph ID · {dishId}</small>}</div>
      <div className="processing-viewer-tools">
        <button type="button" aria-label="缩小" onClick={() => setZoom(value => clamp(value - .1, .5, 2))}><Minus size={15} /></button>
        <span>{Math.round(zoom * 100)}%</span>
        <button type="button" aria-label="放大" onClick={() => setZoom(value => clamp(value + .1, .5, 2))}><Plus size={15} /></button>
        <button type="button" onClick={openLightbox} disabled={!svg}><Maximize2 size={15} />放大查看</button>
        <button type="button" onClick={download} disabled={!svg}><Download size={15} />下载 SVG</button>
      </div>
    </header>
    {svg ? <div className="processing-graph-canvas" role="button" tabIndex={0} aria-label="点击放大查看图谱" onClick={openLightbox} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); openLightbox(); } }}>
      <img src={imageSrc} alt={`${dishName}流程图`} style={{ width: `${zoom * 100}%` }} />
      <span className="r2g-graph-hint">点击放大查看</span>
    </div> : <div className="processing-empty">生成图谱后会在此显示 SVG 视图。</div>}
    {lightboxOpen && svg && createPortal(<div className="r2g-lightbox" role="dialog" aria-modal="true" aria-label={`${dishName} 图谱放大查看`} onClick={() => setLightboxOpen(false)}>
      <div className="r2g-lightbox-panel" onClick={event => event.stopPropagation()}>
        <header>
          <div><span>KNOWLEDGE GRAPH · 放大查看</span><h3>{dishName}</h3>{dishId && <small>Graph ID · {dishId}</small>}</div>
          <div className="r2g-lightbox-tools">
            <button type="button" aria-label="缩小" onClick={() => setLightboxZoom(value => clamp(value - .1, .5, 5))}><Minus size={15} /></button>
            <span>{Math.round(lightboxZoom * 100)}%</span>
            <button type="button" aria-label="放大" onClick={() => setLightboxZoom(value => clamp(value + .1, .5, 5))}><Plus size={15} /></button>
            <button type="button" className="r2g-lightbox-reset" onClick={() => { setLightboxZoom(1); setOffset({ x: 0, y: 0 }); }}>复位</button>
            <button type="button" onClick={download}><Download size={15} />下载 SVG</button>
            <button type="button" className="r2g-lightbox-close" aria-label="关闭" onClick={() => setLightboxOpen(false)}><X size={16} /></button>
          </div>
        </header>
        <div className="r2g-lightbox-stage" ref={stageRef} onMouseDown={startDrag} onMouseMove={moveDrag} onMouseUp={endDrag} onMouseLeave={endDrag}>
          <img src={imageSrc} alt={`${dishName}流程图放大视图`} draggable={false} style={{ width: `${lightboxZoom * 100}%`, transform: `translate(${offset.x}px, ${offset.y}px)` }} />
        </div>
        <footer>滚轮缩放 · 按住拖拽平移 · 点击弹窗外或按 Esc 关闭</footer>
      </div>
    </div>, document.body)}
  </section>;
}
