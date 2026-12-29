import React, { useEffect, useRef, useState } from 'react';
import { Button, EmptyState, ProcessTree } from './components.jsx';
import { api } from './api.js';
import { callText, chinese, executionBody, label, requestError, warningText } from './presentation.js';

export function downloadDocument(value, name = '工艺文件') {
  const url = URL.createObjectURL(new Blob([typeof value === 'string' ? value : JSON.stringify(value, null, 2)], { type: typeof value === 'string' ? 'text/plain;charset=utf-8' : 'application/json;charset=utf-8' }));
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = `${name}.${typeof value === 'string' ? 'txt' : 'json'}`; anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const list = value => Array.isArray(value) ? value : [];
const asText = value => typeof value === 'string' ? value : JSON.stringify(value);
export function processWarnings(result) {
  const body = executionBody(result);
  return [...new Set([...list(body.warnings), ...list(body.unsupported), ...list(result?.warnings)].map(asText))];
}

export function WarningChecklist({ warnings = [] }) {
  const signature = JSON.stringify(warnings), [checked, setChecked] = useState({ signature, values: [] });
  const selected = checked.signature === signature ? checked.values : [];
  if (!warnings.length) return null;
  return <section className="warning-checklist"><h3>人工核对警告</h3><p>已核对 {selected.length}/{warnings.length} 项警告（仅本地确认）</p><p className="muted">勾选只保留在当前查看器，不代表后端审核通过，也不改变设备可执行性。</p>{warnings.map((warning, i) => <label key={i}><input type="checkbox" checked={selected.includes(i)} onChange={() => setChecked({ signature, values: selected.includes(i) ? selected.filter(n => n !== i) : [...selected, i] })}/><span>{warningText(warning)}</span></label>)}</section>;
}

export function ProcessFileViewer({ body, title = '设备工艺', downloadSlot }) {
  const calls = list(body?.calls);
  return <section className="process-file-viewer"><header className="viewer-heading"><div><span className="section-kicker">函数调用</span><h3>{title}</h3><p>{calls.length} 条原始函数调用 · 设备指令未下发</p></div>{downloadSlot}</header>
    {list(body?.unsupported).length > 0 && <div className="notice warning"><strong>存在不支持的物料或动作</strong><ul>{body.unsupported.map((entry, i) => <li key={i}>{warningText(entry)}</li>)}</ul></div>}
    {calls.length ? <ol className="process-call-cards">{calls.map((call, i) => <li key={i}><b>{String(i + 1).padStart(2, '0')}</b><div><strong>{callText(call)}</strong><code className="literal-data">{call}</code></div></li>)}</ol> : <p className="muted">该文件没有函数调用列表，不能推测执行步骤。</p>}
    <details className="section-space"><summary>原始执行函数文本</summary><pre className="raw-text literal-data">{calls.join('\n') || JSON.stringify(body, null, 2)}</pre></details>
  </section>;
}

export function MideaWorkflowViewer({ body, title = '设备工作流', downloadSlot }) {
  const steps = list(body?.cooking_workflow);
  return <section className="midea-workflow-viewer"><header className="viewer-heading"><div><span className="section-kicker">执行参考</span><h3>{title}</h3><p>{steps.length} 个工作流步骤 · 设备指令未下发</p></div>{downloadSlot}</header>
    {steps.length ? <ol className="midea-workflow-list">{steps.map((step, i) => <li key={step.step_id || i}><div className="midea-step-head"><b>{String(i + 1).padStart(2, '0')}</b><strong><code className="literal-data">{step.step_id ?? '未记录编号'}</code> · {label(step.action, '动作待确认')}</strong><span>{label(step.executor, '执行方式未记录')}</span>{step.requires_confirmation === true && <span className="badge warning">需要人工确认</span>}</div><p>{chinese(step.instruction, '未记录操作说明')}</p><dl><dt>模式</dt><dd>{step.parameters?.mode == null ? '未记录' : label(step.parameters.mode, '模式待确认')}</dd><dt>温度</dt><dd>{step.parameters?.temperature_c == null ? '未记录' : `${step.parameters.temperature_c} 摄氏度`}</dd><dt>时长</dt><dd>{step.parameters?.duration_seconds == null ? '未记录' : `${step.parameters.duration_seconds} 秒`}</dd><dt>人工确认</dt><dd>{step.requires_confirmation == null ? '未记录' : step.requires_confirmation ? '需要' : '未要求'}</dd><dt>备注</dt><dd>{chinese(step.parameters?.note, '未记录')}</dd></dl></li>)}</ol> : <p className="muted">当前文件没有工作流步骤，不能补造模式、温度或时长。</p>}
  </section>;
}

export function executionType(result, devices) {
  const envelope = result?.artifact || result?.payload || result || {}, body = executionBody(result);
  const deviceId = result?.device_id || envelope.device_id;
  const descriptor = (devices?.devices || devices)?.[deviceId];
  return descriptor?.adapter || descriptor?.device_type || descriptor?.type || body.device_type || '';
}

export function OpenFireWorkflowViewer({ body, title = '设备执行参考', downloadSlot }) {
  const steps = list(body?.cooking_workflow);
  const value = item => item == null || item === '' ? '未记录' : typeof item === 'object' ? JSON.stringify(item) : String(item);
  const sections = [['material_bindings', '物料绑定'], ['equipment_bindings', '设备绑定'], ['conditions', '条件'],
    ['calibration_profiles', '标定配置'], ['realization_mappings', '实现映射'], ['state_definitions', '状态定义']];
  return <section className="openfire-workflow-viewer"><header className="viewer-heading"><div><h3>{title}</h3><p>{steps.length} 个步骤 · {label(body?.validation?.status)} · 设备指令未下发</p></div>{downloadSlot}</header>
    {body?.validation?.status !== 'EXECUTABLE' && <div className="notice warning">部分适配，仅供人工核对，不可直接下发</div>}
    <ol className="openfire-workflow-list midea-workflow-list">{steps.map(step => <li key={step.step_id}>
      <div className="midea-step-head"><b>{step.step_id}</b><strong>{label(step.action)}</strong><code className="literal-data">{step.function_ref}</code><span>{label(step.executor)}</span><span className="badge">{label(step.binding_status)}</span>{step.requires_confirmation && <span className="badge warning">需要人工确认</span>}</div>
      <p>{step.instruction || '未记录'}</p><dl><dt>温度</dt><dd>{step.parameters?.temperature_c == null ? '未记录' : `${step.parameters.temperature_c} ℃`}</dd>
        <dt>时长</dt><dd>{step.parameters?.duration_seconds == null ? '未记录' : `${step.parameters.duration_seconds} 秒`}</dd>
        <dt>原始动作</dt><dd>{list(step.parameters?.actions).map(value).join('、') || '未记录'}</dd>
        <dt>原始时间</dt><dd>{list(step.parameters?.times).map(value).join('、') || '未记录'}</dd>
        <dt>前置依赖</dt><dd>{list(step.preconditions).join('、') || '未记录'}</dd><dt>完成条件</dt><dd>{value(step.completion_condition)}</dd>
        <dt>控制类型</dt><dd>{label(step.control?.type, '未记录')}</dd></dl></li>)}</ol>
    {sections.map(([field, name]) => <details className="section-space" key={field}><summary>{name}（{list(body?.[field]).length}）</summary>{list(body?.[field]).length ? <pre className="raw-text literal-data">{JSON.stringify(body[field], null, 2)}</pre> : <p>无{name}</p>}</details>)}
    <details className="section-space"><summary>未绑定资源</summary>{list(body?.validation?.unresolved_bindings).length ? <pre className="literal-data">{body.validation.unresolved_bindings.join('\n')}</pre> : <p>无未绑定资源记录</p>}</details>
  </section>;
}

export function DeviceProcessViewer({ result, devices, onDownload, showWarnings = true }) {
  const body = executionBody(result), type = executionType(result, devices), warnings = processWarnings(result);
  const id = result?.device_id || result?.artifact?.device_id || result?.payload?.device_id;
  const catalogue = devices?.devices || devices || {};
  const spec = id ? catalogue[id] : Object.values(catalogue).find(d => d.adapter === type);
  const filename = (spec?.display_name || spec?.name || result?.display_name || '未知设备') + '工艺';
  const download = <Button variant="secondary small" icon="download" onClick={() => result?.url && onDownload ? onDownload(result.url, filename) : downloadDocument(result, filename)}>下载工艺文件</Button>;
  const viewer = type === 'openfire' ? <OpenFireWorkflowViewer title={filename} body={body} downloadSlot={download}/> : type === 'btbu' || type === 'robot' ? <ProcessFileViewer title={filename} body={body} downloadSlot={download}/> : type === 'midea' || type === 'steam_roast' ? <MideaWorkflowViewer title={filename} body={body} downloadSlot={download}/> : <div className="notice info">未声明可识别的设备类型，保留通用内容和原始文件。{download}{body?.root_function && <ProcessTree node={body.root_function}/>}</div>;
  return <div className="device-process-viewer">{showWarnings && <WarningChecklist warnings={warnings}/>} {viewer}<details className="section-space"><summary>执行文件原文</summary><pre className="raw-text literal-data">{JSON.stringify(result, null, 2)}</pre></details></div>;
}

export function ExecutionStepsTable({ result, devices }) {
  const body = executionBody(result), type = executionType(result, devices), envelope = result?.artifact || result?.payload || result || {};
  const deviceId = result?.device_id || envelope.device_id, descriptor = (devices?.devices || devices)?.[deviceId];
  const deviceName = descriptor?.display_name || descriptor?.name || result?.display_name || '未知设备';
  const steps = type === 'btbu' || type === 'robot' ? list(body.calls).map(call => ({ operation: callText(call), confirmation: '未提供逐调用确认标记' })) : list(body.cooking_workflow).map(step => ({ operation: chinese(step.instruction, label(step.action, '工艺操作')), action: label(step.action, '待确认'), executor: label(step.executor, '未记录'), confirmation: step.requires_confirmation == null ? '未记录' : step.requires_confirmation ? '需要人工确认' : '未要求' }));
  if (!steps.length) return <p className="muted">当前产物未提供执行步骤表。</p>;
  return <div className="table-scroll"><table className="execution-table"><thead><tr><th>序号</th><th>操作与动作</th><th>设备与执行方式</th><th>人工确认</th></tr></thead><tbody>{steps.map((step, i) => <tr key={i}><td>{String(i + 1).padStart(2, '0')}</td><td>{step.action && <span className="badge">{step.action}</span>}<p>{step.operation}</p></td><td>{deviceName}{step.executor && <small> · {step.executor}</small>}</td><td>{step.confirmation}</td></tr>)}</tbody></table></div>;
}

function StepFields({ step }) {
  const params = step.params || step, input = step.inputs || step.input_state, output = step.outputs || step.output_state;
  return <div className="step-layer-fields"><dl><dt>动作</dt><dd>{list(params.actions).map(value => chinese(value)).join('、') || '未记录'}</dd><dt>时间</dt><dd>{list(params.times).map(value => chinese(value, String(value).replace(/s$/, ' 秒'))).join('、') || '未记录'}</dd><dt>依赖</dt><dd>{Array.isArray(params.depends_on) ? params.depends_on.length ? <code className="literal-data">{params.depends_on.join('、')}</code> : '明确无前置依赖' : '未记录'}</dd></dl><div className="state-transition"><span><small>输入状态</small>{chinese(input?.name, '未记录')}<em>{label(input?.category, '类别未记录')}</em></span><b aria-hidden="true">→</b><span><small>输出状态</small>{chinese(output?.name, '未记录')}<em>{label(output?.category, '类别未记录')}</em></span></div></div>;
}

export function StepLayers({ data }) {
  const source = data?.process || data?.canonical || data;
  let phases = [];
  if (source?.root_function) {
    phases = list(source.root_function.children).filter(node => node.kind === 'stage').map((phase, i) => ({ name: phase.name, ord: phase.params?.ord ?? i + 1,
      groups: list(phase.children).filter(node => node.kind === 'abstract').map(group => ({ name: group.name, steps: list(group.children).filter(node => node.kind === 'leaf') })) }));
  } else if (source?.phases && source?.abstracts && source?.steps && (source.recipe_id || source.dish?.dish_id)) {
    const rid = source.recipe_id || source.dish.dish_id;
    phases = source.phases.map(phase => ({ name: phase.name, ord: phase.ord, groups: list(source.abstracts[String(phase.ord)]).map((group, i) => ({ name: group.name, steps: list(source.steps[`${rid}_ph${phase.ord}_ab${i}`]) })) }));
  }
  if (!phases.length) return <p className="notice info">当前结果未包含四层步骤结构，不能补造阶段、步骤或依赖。</p>;
  return <section className="step-layers"><h3>四层步骤结构</h3><p className="muted">阶段 → 抽象步骤 → 具体步骤 → 动作、时间、依赖与状态。仅呈现当前资产明确提供的字段。</p>{phases.map((phase, i) => <details className="layer-phase" open key={i}><summary><b>{String(phase.ord).padStart(2, '0')}</b><span>阶段 · {chinese(phase.name)}</span></summary>{phase.groups.length ? phase.groups.map((group, j) => <details className="layer-abstract" open key={j}><summary>抽象步骤 · {chinese(group.name)}</summary>{group.steps.length ? group.steps.map((step, k) => <article className="layer-step" key={step.function_id || step.step_id || k}><header><span>具体步骤 {k + 1}</span><code className="literal-data">{step.params?.step_id || step.step_id || step.source_ref?.key || '未记录编号'}</code></header><h4>{chinese(step.name, '未记录步骤名称')}</h4><StepFields step={step}/></article>) : <p className="muted">该抽象步骤未提供具体步骤。</p>}</details>) : <p className="muted">该阶段未提供抽象步骤。</p>}</details>)}</section>;
}

export function SavedDeviceProcesses({ recipeId, devices, onDownload }) {
  const [versions, setVersions] = useState([]), [selected, setSelected] = useState(''), [artifact, setArtifact] = useState(null), [error, setError] = useState(''), [loading, setLoading] = useState(false);
  const request = useRef(0);
  useEffect(() => {
    const abort = new AbortController(); setVersions([]); setSelected(''); setArtifact(null); setError(''); setLoading(false);
    api(`/api/recipes/${encodeURIComponent(recipeId)}/assets`, { signal: abort.signal }).then(data => {
      const files = (data.versions || []).filter(item => item.kind === 'artifact' && item.status === 'valid' && item.natural_keys?.device_id);
      setVersions(files); if (files.length) setSelected(String(files.length - 1));
    }).catch(e => { if (e.name !== 'AbortError') setError(requestError(e)); });
    return () => abort.abort();
  }, [recipeId]);
  useEffect(() => {
    const version = versions[Number(selected)]; if (!version || selected === '') return;
    const abort = new AbortController(), current = ++request.current;
    setLoading(true); setError(''); setArtifact(null);
    api(version.url, { signal: abort.signal }).then(value => { if (current === request.current) setArtifact({ artifact: value.payload, device_id: version.natural_keys.device_id, url: version.url, status: 'valid', dispatched: false }); }).catch(e => { if (e.name !== 'AbortError' && current === request.current) setError(requestError(e)); }).finally(() => { if (current === request.current) setLoading(false); });
    return () => { abort.abort(); request.current++; };
  }, [selected, versions]);
  return <section className="saved-device-processes"><h3>已保存的设备执行资产</h3><p className="muted">读取真实版本记录，不自动生成或下发设备指令；旧版本可能对应较早工艺，请核对来源版本。</p>{error && <p className="notice danger">{error}</p>}{versions.length ? <><label>选择设备与文件版本<select value={selected} onChange={event => setSelected(event.target.value)}>{versions.map((v, i) => <option value={i} key={v.asset_id + ':' + v.revision}>{devices?.devices?.[v.natural_keys.device_id]?.display_name || '未知设备'} · 第 {v.revision} 版</option>)}</select></label>{loading && <p role="status">正在读取执行文件…</p>}{artifact && <DeviceProcessViewer key={artifact.url} result={artifact} devices={devices} onDownload={onDownload}/>}</> : <EmptyState title="暂无已保存的当前设备工艺" text="标准工艺不等于设备执行文件。需要时可在执行中心显式生成；历史参考可在版本记录中下载。"/>}</section>;
}
