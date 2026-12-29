import React,{useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {Icon} from '../components.jsx'
const ArrowRight=props=><Icon {...props} name='arrow'/>
const ChevronUp=props=><Icon {...props} name='up'/>
const ChevronDown=props=><Icon {...props} name='down'/>
const AlertCircle=props=><Icon {...props} name='alert'/>
const CheckCircle2=props=><Icon {...props} name='check'/>
const LoaderCircle=props=><Icon {...props} name='refresh'/>
const Download=props=><Icon {...props} name='download'/>
const Maximize2=props=><Icon {...props} name='expand'/>
const Minus=props=><Icon {...props} name='minus'/>
const Plus=props=><Icon {...props} name='plus'/>
const X=props=><Icon {...props} name='close'/>
export function PageHeader({ eyebrow, title, description, action }) { return <div className="page-header"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1>{description&&<p>{description}</p>}</div>{action&&<div className="header-actions">{action}</div>}</div> }
export function Card({ children, className='' }) { return <section className={`card ${className}`}>{children}</section> }
export function SectionTitle({ title, hint, action }) { return <div className="section-title"><div><h2>{title}</h2>{hint&&<span>{hint}</span>}</div>{action}</div> }
export function Badge({ children, tone='neutral' }) { return <span className={`badge ${tone}`}>{children}</span> }
export function Button({ children, variant='primary', onClick, icon:Icon, disabled=false }) { return <button className={`btn ${variant}`} onClick={onClick} disabled={disabled}>{Icon&&<Icon size={15}/>} {children}</button> }
export function RecipeDisplay({ recipe, title, subtitle, variant = 'simple', collapsible = false }) {
  const [expanded, setExpanded] = useState(true);
  return <section className={`processing-recipe processing-recipe-${variant}`}>
    <header><div><h3>{title}</h3>{subtitle && <p>{subtitle}</p>}</div>{collapsible && <button type="button" onClick={() => setExpanded(value => !value)} aria-label={expanded ? '收起菜谱' : '展开菜谱'}>{expanded ? <ChevronUp size={17} /> : <ChevronDown size={17} />}</button>}</header>
    {expanded && <div className="processing-recipe-body">
      <div className="processing-recipe-meta"><strong>{recipe.name}</strong>{recipe.category && <span>{recipe.category}</span>}</div>
      <div className="processing-recipe-columns"><div><h4>食材 <small>{recipe.ingredients.length}</small></h4><ul>{recipe.ingredients.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul></div><div><h4>步骤 <small>{recipe.steps.length}</small></h4><ol>{recipe.steps.map((step, index) => <li key={`${index}-${step}`}>{step}</li>)}</ol></div></div>
    </div>}
  </section>;
}

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

export function GraphViewer({ svg, dishName = 'recipe-graph', dishId }) {
  const [zoom, setZoom] = useState(1);
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [lightboxZoom, setLightboxZoom] = useState(1);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const dragRef = useRef(null);
  const stageRef = useRef(null);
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
    const onKeyDown = (event) => {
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
    const onWheel = (event) => {
      event.preventDefault();
      setLightboxZoom(value => clamp(value + (event.deltaY < 0 ? 0.1 : -0.1), 0.5, 5));
    };
    node.addEventListener('wheel', onWheel, { passive: false });
    return () => node.removeEventListener('wheel', onWheel);
  }, [lightboxOpen]);

  const startDrag = (event) => {
    if (event.button !== 0) return;
    dragRef.current = { x: event.clientX, y: event.clientY, ox: offset.x, oy: offset.y };
    event.currentTarget.classList.add('is-dragging');
  };
  const moveDrag = (event) => {
    const drag = dragRef.current;
    if (!drag) return;
    setOffset({ x: drag.ox + event.clientX - drag.x, y: drag.oy + event.clientY - drag.y });
  };
  const endDrag = (event) => {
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
    </div>, document.querySelector(".v13-user") || document.body)}
  </section>;
}

export function ProcessFileViewer({ title, content, steps, warnings, onDownload }) {
  return <section className="processing-viewer processing-file-viewer">
    <header><div><span>PROCESS FILE</span><h2>{title}</h2><small>{steps.length} 个流程步骤 · {warnings.length} 项人工核对</small></div><button type="button" onClick={onDownload}><Download size={15} />下载工艺文件</button></header>
    {!!warnings.length && <div className="processing-warnings"><strong>人工核对项</strong><ul>{warnings.map((warning, index) => <li key={`${warning}-${index}`}>{warning}</li>)}</ul></div>}
    {!!steps.length && <div className="processing-call-list">{steps.map((step, index) => <article key={step.id}><b>{String(index + 1).padStart(2, '0')}</b><div><strong>{step.name}</strong>{!!step.actions.length && <code>{step.actions.join(' · ')}</code>}</div></article>)}</div>}
    <pre className="processing-file-content">{content}</pre>
  </section>;
}

export function MideaWorkflowViewer({ title, steps, warnings, onDownload }) {
  return <Card className="process-content-card midea-workflow-viewer">
    <SectionTitle title={title} hint={`${steps.length} 个工作流步骤`} action={<button type="button" className="btn secondary" onClick={onDownload}><Download size={15} /> 下载 JSON</button>} />
    {warnings.length > 0 && <div className="dispatch-device-warning"><strong>人工核对</strong><ul>{warnings.map((warning, index) => <li key={`${index}-${warning}`}>{warning}</li>)}</ul></div>}
    {!steps.length ? <p className="workspace-note">当前文件没有工作流步骤。</p> : <ol className="midea-workflow-list">{steps.map(step => <li key={step.step_id}>
      <div><strong>{step.step_id} · {step.action}</strong><span>{step.executor}{step.requires_confirmation ? ' · 需人工确认' : ''}</span></div>
      <p>{step.instruction}</p>
      <dl>{step.parameters.mode && <><dt>模式</dt><dd>{step.parameters.mode}</dd></>}{step.parameters.temperature_c != null && <><dt>温度</dt><dd>{step.parameters.temperature_c}℃</dd></>}{step.parameters.duration_seconds != null && <><dt>时长</dt><dd>{step.parameters.duration_seconds} 秒</dd></>}{step.parameters.note && <><dt>备注</dt><dd>{step.parameters.note}</dd></>}</dl><small>{step.source_function_id}</small>
    </li>)}</ol>}
  </Card>;
}

export function ProgressIndicator({ status, currentStage, progress, message, error }) {
  if (status === 'idle' && !message && !error) return null;
  const percent = progress === undefined ? undefined : Math.min(100, Math.max(0, progress));
  return <div className={`processing-progress processing-progress-${status}`} role={status === 'error' ? 'alert' : 'status'}>
    <div className="processing-progress-head">
      {status === 'processing' && <LoaderCircle className="spin" size={19} />}
      {status === 'success' && <CheckCircle2 size={19} />}
      {status === 'error' && <AlertCircle size={19} />}
      <div><strong>{status === 'processing' ? '正在处理' : status === 'success' ? '处理完成' : status === 'error' ? '处理失败' : '等待开始'}</strong>{currentStage && <span>{currentStage}</span>}</div>
    </div>
    {percent !== undefined && status === 'processing' && <div className="processing-progress-track"><i style={{ width: `${percent}%` }} /></div>}
    {message && <p>{message}</p>}{error && <p className="processing-progress-error">{error}</p>}
  </div>;
}

export function WorkflowNavigation({ label, onNext, disabled = false }) {
  return <div className="processing-workflow-navigation"><button type="button" onClick={onNext} disabled={disabled}>{label}<ArrowRight size={16} /></button></div>;
}

export function VideoPlayer({ src, poster, title, children, ...props }) {
  return <video src={src} poster={poster} aria-label={title} {...props}>{children ?? '您的浏览器不支持 HTML5 视频播放。'}</video>;
}

export function ResultComparison({ originalSteps, refinedSteps }) {
  const rows = Array.from({ length: Math.max(originalSteps.length, refinedSteps.length) }, (_, index) => ({ original: originalSteps[index], refined: refinedSteps[index] }));
  return <section className="processing-comparison"><div className="processing-section-heading"><div><span>RESULT COMPARISON</span><h2>处理前后对照</h2></div><small>{rows.filter(row => row.original !== row.refined).length} 项步骤有变化</small></div>
    <div className="processing-comparison-rows">{rows.map((row, index) => <article key={index}><b>{String(index + 1).padStart(2, '0')}</b><p>{row.original ?? '—'}</p><p className={row.original !== row.refined ? 'changed' : ''}>{row.refined ?? '—'}</p></article>)}</div>
    {!rows.length && <p className="workspace-note">精细化结果生成后会显示步骤对照。</p>}
  </section>;
}

