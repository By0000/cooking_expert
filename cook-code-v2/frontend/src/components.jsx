import React, { useEffect, useId, useRef, useState } from 'react';
import { callText, chinese, executionBody, label, recipeName, toolNames, warningText } from './presentation.js';
import { LayerGraph } from './graph.jsx';
import { DeviceProcessViewer, ExecutionStepsTable, processWarnings } from './process.jsx';
export { StepLayers } from './process.jsx';

const paths = {
  up:'M5 16l7-8 7 8',down:'M5 8l7 8 7-8',minus:'M4 12h16',expand:'M3 9V3h6 M15 3h6v6 M21 15v6h-6 M9 21H3v-6',alert:'M12 3L2 21h20Z M12 10v4 M12 17v1',

  video: 'M3 5h13v14H3Z M16 9l5-3v12l-5-3',
  home: 'M3 10 12 3l9 7v10H3Z M9 20v-7h6v7',
  book: 'M12 6C8 3 4 4 3 5v15c4-2 7-1 9 1 2-2 5-3 9-1V5c-1-1-5-2-9 1Z M12 6v15',
  chat: 'M4 4h16v12H9l-5 4Z M8 8h8 M8 12h5',
  process: 'M6 3h9l4 4v14H6Z M14 3v5h5 M9 12h7 M9 16h7',
  graph: 'M9 5H5v4h4Z M19 5h-4v4h4Z M14 16h-4v4h4Z M7 9l5 7 5-7',
  device: 'M5 6h14v14H5Z M9 2v4 M15 2v4 M8 11h2 M14 11h2 M9 16h6',
  settings: 'M4 6h16 M4 12h16 M4 18h16 M8 3v6 M16 9v6 M10 15v6',
  arrow: 'M4 12h16 M14 6l6 6-6 6',
  back: 'M20 12H4 M10 6l-6 6 6 6',
  refresh: 'M20 10a8 8 0 1 0-2 8 M20 4v6h-6',
  chef: 'M6 12a4 4 0 0 1-1-8 4 4 0 0 1 7-1 4 4 0 0 1 7 1 4 4 0 0 1-1 8v8H6Z M6 16h12',
  plus: 'M12 4v16 M4 12h16',
  check: 'm5 12 4 4L19 6',
  folder: 'M3 6h7l2 2h9v12H3Z',
  close: 'M6 6l12 12 M18 6 6 18',
  minus: 'M5 12h14',
  expand: 'M8 3H3v5 M16 3h5v5 M3 16v5h5 M21 16v5h-5',
  download: 'M12 3v12 M7 10l5 5 5-5 M4 16v5h16v-5',
  warning: 'm12 3 10 18H2Z M12 8v6 M12 17v1',
};

export function Icon({ name = 'process', size = 20 }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name] || paths.process}/></svg>;
}

export function Badge({ value, children, tone }) {
  const success = ['HIT', 'complete', 'REAL', 'imported', 'valid'].includes(value);
  const danger = ['error', 'failed', 'timeout'].includes(value);
  return <span className={`badge ${tone || (success ? 'success' : danger ? 'danger' : 'neutral')}`}>{children || label(value)}</span>;
}

export function Empty({ title = '请先选择一份菜谱', text = '在菜谱库中选择已有菜谱，或先录入并编译一份新菜谱。', action }) {
  return <div className="empty"><span className="empty-icon"><Icon name="folder" size={30}/></span><h3>{title}</h3><p>{text}</p>{action}</div>;
}

export function Card({ title, description, actions, children, className = '' }) {
  return <section className={`card ${className}`}>{title && <div className="card-heading"><div><h2>{title}</h2>{description && <p>{description}</p>}</div>{actions}</div>}{children}</section>;
}

export function Button({ children, icon, variant = 'primary', className = '', type = 'button', ...props }) {
  return <button type={type} className={`button ${variant} ${className}`} {...props}>{icon && <Icon name={icon} size={16}/>}<span>{children}</span></button>;
}

let modalCount = 0, previousOverflow = '';
export function Modal({ title, children, onClose, footer, className = '', role = 'dialog', busy = false }) {
  const panel = useRef(null), close = useRef(onClose), blocked = useRef(busy), heading = useId();
  close.current = onClose; blocked.current = busy;
  useEffect(() => {
    const previous = document.activeElement;
    if (modalCount++ === 0) { previousOverflow = document.body.style.overflow; document.body.style.overflow = 'hidden'; }
    panel.current?.focus();
    const keyboard = event => {
      const panels = document.querySelectorAll('.ui-modal-panel');
      if (panels[panels.length - 1] !== panel.current) return;
      if (event.key === 'Escape' && !blocked.current) { event.preventDefault(); close.current?.(); }
      if (event.key === 'Tab') {
        const elements = [...panel.current.querySelectorAll('button:not(:disabled),input:not(:disabled),textarea:not(:disabled),select:not(:disabled),[tabindex="0"]')].filter(node => node.getClientRects().length);
        const first = elements[0], last = elements.at(-1);
        if (!first) { event.preventDefault(); panel.current.focus(); }
        else if (event.shiftKey && (document.activeElement === first || document.activeElement === panel.current)) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && (document.activeElement === last || document.activeElement === panel.current)) { event.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener('keydown', keyboard);
    return () => { document.removeEventListener('keydown', keyboard); if (--modalCount === 0) document.body.style.overflow = previousOverflow; if (previous?.isConnected) previous.focus(); };
  }, []);
  return <div className="ui-modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose?.(); }}><section className={`ui-modal-panel ${className}`} ref={panel} tabIndex={-1} role={role} aria-modal="true" aria-labelledby={heading}><header className="ui-modal-head"><h2 id={heading}>{title}</h2><Button variant="ghost" icon="close" aria-label="关闭弹窗" disabled={busy} onClick={onClose}>关闭</Button></header><div className="ui-modal-body">{children}</div>{footer && <footer className="ui-modal-foot">{footer}</footer>}</section></div>;
}

export function ConfirmDialog({ open, title = '请确认操作', message, onConfirm, onCancel, busy = false, confirmText = '确认', variant = 'danger' }) {
  if (!open) return null;
  return <Modal title={title} onClose={onCancel} busy={busy} role="alertdialog" className="confirm-panel" footer={<><Button variant="secondary" disabled={busy} onClick={onCancel}>取消</Button><Button variant={variant} disabled={busy} onClick={onConfirm}>{busy ? '正在处理…' : confirmText}</Button></>}><div className="confirm-message"><Icon name="warning" size={28}/><div>{message}</div></div></Modal>;
}

export function Breadcrumb({ items }) {
  return <nav className="breadcrumb" aria-label="面包屑导航">{items.map((item, i) => <React.Fragment key={i}>{i > 0 && <span aria-hidden="true">／</span>}{item.onClick ? <button onClick={item.onClick}>{item.label}</button> : <strong aria-current={i === items.length - 1 ? 'page' : undefined}>{item.label}</strong>}</React.Fragment>)}</nav>;
}

export function Progress({ value, title = '处理进度' }) {
  const finite = Number.isFinite(value), percent = finite ? Math.min(100, Math.max(0, value)) : undefined;
  return <div className="ui-progress" role="progressbar" aria-label={title} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}><div style={{ width: `${percent ?? 25}%` }} className={finite ? '' : 'indeterminate'}/><span>{title} · {finite ? `${Math.round(percent)}%` : '等待服务端进度'}</span></div>;
}

export function StatCard({ title, value, unit, detail, icon = 'book' }) {
  return <div className="stat-card"><Icon name={icon}/><span>{title}</span><strong>{value ?? '—'}<small>{unit}</small></strong>{detail && <small>{detail}</small>}</div>;
}
export const EmptyState = Empty;

export function Ingredients({ items = [] }) {
  if (!items.length) return <p className="muted">暂未记录食材明细。</p>;
  return <div className="table-scroll"><table><thead><tr><th>食材名称</th><th>用量</th><th>单位</th><th>类别</th></tr></thead><tbody>{items.map((item, index) => <tr key={index}><td>{chinese(typeof item === 'string' ? item : item.name)}</td><td>{typeof item === 'string' || item.amount == null ? '未单独记录' : item.amount}</td><td>{typeof item === 'string' ? '未单独记录' : chinese(item.unit, '未记录')}</td><td>{label(item.category, '食材')}</td></tr>)}</tbody></table></div>;
}

export function ProcessTree({ node, depth = 0 }) {
  if (!node) return <p className="muted">暂无标准工艺。</p>;
  const children = node.children || [];
  const detail = [...(node.params?.actions || []), ...(node.params?.times || [])].map(x => chinese(x)).join('、');
  return <div className={`process-node depth-${Math.min(depth, 3)}`}><details open={depth < 2}><summary><span className="node-kind">{label(node.kind, '步骤')}</span><strong>{chinese(node.name, label(node.kind, '工艺步骤'))}</strong>{children.length > 0 && <small>{children.length} 项</small>}</summary>{detail && <p className="step-detail">{detail}</p>}{children.map((child, i) => <ProcessTree key={i} node={child} depth={depth + 1}/>)}</details></div>;
}

export function ExecutionResult({ result, onDownload, devices }) {
  if (!result) return null;
  return <ExecutionResultContent key={JSON.stringify(result)} result={result} onDownload={onDownload} devices={devices}/>;
}

function ExecutionResultContent({ result, onDownload, devices }) {
  const body = executionBody(result);
  const warnings = processWarnings(result);
  const confirm = result.requires_review || warnings.length > 0 || (body.cooking_workflow || []).some(step => step.requires_confirmation);
  return <div className="execution-result"><div className="result-strip"><Badge value={result.status}/><span>{devices?.devices?.[result.device_id]?.display_name || result.display_name || '未知设备'}</span><span>设备指令未下发</span></div>{result.dispatched === true && <p className="notice danger">返回状态与当前未开放派发能力不一致，请人工核实。本页面不确认真实执行。</p>}{confirm && <div className="notice warning"><strong>需要人工检查</strong><p>存在人工操作、默认参数或不支持的步骤，核对警告不会将产物变成已审核或已执行。</p></div>}<p className="muted">{chinese(result.reason || result.message, '当前内容为已生成的设备执行资产，仅供查看与核对。')}</p><ExecutionStepsTable result={result} devices={devices}/><DeviceProcessViewer result={result} devices={devices} onDownload={onDownload}/></div>;
}

export function GraphSummary({ data }) {
  if (!data) return <p className="muted">正在读取图谱信息。</p>;
  const graph = data.projection || data;
  if (data.recipes) return <p>匹配菜谱数量：{data.recipes.length} 份</p>;
  const nodes = graph.nodes || [];
  const relations = graph.relationships || [];
  const groups = nodes.reduce((all, node) => ({ ...all, [node.label]: (all[node.label] || 0) + 1 }), {});
  return <><div className="result-strip"><Badge value={graph.sync_status || data.status || 'pending'}/><span>{nodes.length} 个节点</span><span>{relations.length} 条关系</span>{graph.stale && <Badge tone="warning">来源已更新</Badge>}</div><div className="graph-groups">{Object.entries(groups).map(([kind, count]) => <div key={kind}><Icon name="graph"/><strong>{label(kind, '关联实体')}</strong><b>{count}</b></div>)}</div><div className="table-scroll"><table><thead><tr><th>实体类型</th><th>名称或说明</th></tr></thead><tbody>{nodes.slice(0, 40).map((node, i) => <tr key={i}><td>{label(node.label, '关联实体')}</td><td>{chinese(node.properties?.name || node.properties?.action || node.properties?.instruction, `第 ${i + 1} 项记录`)}</td></tr>)}</tbody></table></div>{nodes.length > 40 && <p className="muted">此处展示前 40 项记录，完整数据已保存在资产库中。</p>}</>;
}

export function GraphResult({ data }) {
  if (data?.recipes) return <GraphSummary data={data}/>;
  return <><GraphSummary data={data}/><LayerGraph data={data}/></>;
}

export function ToolResult({ tool, result = {}, onSelect, onDownload }) {
  if (result.status === 'error' || result.status === 'failed') return <div className="notice danger">{chinese(result.message, '处理失败，请检查模型配置、菜谱输入或后端服务。')}</div>;
  if (result.status === 'pending_review') return <div className="notice warning">菜谱校验未通过，需要人工审核。系统不会自动批准或继续派发。</div>;
  if (['missing', 'needs_recipe_id', 'needs_process', 'needs_input', 'STALE', 'timeout', 'limit'].includes(result.status)) return <div className="notice warning"><Badge value={result.status}/><p>{chinese(result.message, '所需信息或有效资产尚未准备完成，请检查当前菜谱与任务状态。')}</p></div>;
  if (tool === 'list_recipes') return result.recipes?.length ? <div className="inline-recipes">{result.recipes.map((row, i) => <button key={i} onClick={() => onSelect(row.recipe_id)}><Icon name="book"/><span>{recipeName(row)}</span><Badge value={row.status}/></button>)}</div> : <p className="muted">没有找到匹配的菜谱，请补充名称或先录入菜谱。</p>;
  if (tool === 'get_process' && result.process) return <><Badge value={result.status}/><ProcessTree node={result.process.root_function}/></>;
  if (tool === 'list_devices') return <div className="device-mini-list">{Object.entries(result.devices || {}).map(([id, d]) => <div key={id}><Icon name="device"/><strong>{d.display_name || d.name || '未知设备'}</strong><p>{d.requires_recipe_validation ? '按菜谱逐项适配，结果需校验' : '请先核对适配能力'}</p><small>真实设备派发未开放</small></div>)}</div>;
  if (tool === 'build_execution') return <ExecutionResult result={result} onDownload={onDownload}/>;
  if (tool === 'query_graph') return <GraphResult data={result}/>;
  if (tool === 'get_assets') return <><Badge value={result.status}/><div className="table-scroll"><table><thead><tr><th>资产类型</th><th>版本</th></tr></thead><tbody>{(result.versions || []).map((version, i) => <tr key={i}><td>{label(version.kind, '业务资产')}</td><td>第 {version.revision} 版</td></tr>)}</tbody></table></div></>;
  return <div className="result-strip">{result.status && <Badge value={result.status}/>}<span>{chinese(result.message || result.reason, '工具处理已结束，请在资源库中查看结果。')}</span>{result.url && <button className="button secondary small" onClick={() => onDownload(result.url, '业务结果')}>下载结果文件</button>}</div>;
}

export function AgentResult({ data, onSelect, onDownload }) {
  const trace = data.trace || (data.tool ? [{ tool: data.tool, result: data.result }] : []);
  return <div className="agent-result"><div className="result-strip"><Badge value={data.mode}/>{data.status && <Badge value={data.status}/>}</div><p className="assistant-text">{chinese(data.message, '本次处理已结束，请查看下方真实业务结果。')}</p>{data.model_reply && <p className="assistant-text">{chinese(data.model_reply, '模型已完成回复，请以工具返回的结果为准。')}</p>}{trace.map((entry, i) => <details className="tool-result" key={i} open={trace.length === 1 || i === trace.length - 1}><summary><Icon name="process" size={16}/>{toolNames[entry.tool] || '业务工具结果'}{entry.result?.status && <Badge value={entry.result.status}/>}</summary><ToolResult tool={entry.tool} result={entry.result} onSelect={onSelect} onDownload={onDownload}/></details>)}</div>;
}
