import React, { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Descriptions, Input, InputNumber, Modal, Select, Space, Table, Tabs, Tag } from 'antd';
import { ArrowLeftOutlined, ReloadOutlined, SaveOutlined } from '@ant-design/icons';
import { allRecords, archiveRecord, editRecord, impact, record, restoreRecord } from '../api/knowledgeBase.js';
import { assets, deleteRecipe, editRecipe, readAsset, recipe, restoreRecipe, refinementHistory, saveManualRefinement, adoptRefinement } from '../api/recipes.js';
import { clone, diffFields, displayName, inputPayload, LAYERS, pretty } from '../utils/data.js';
import { deviceGraph, processGraph } from '../utils/graphs.js';
import GraphViewer from '../components/GraphViewer.jsx';
import JsonViewer from '../components/JsonViewer.jsx';
import StatusTag from '../components/StatusTag.jsx';
import useJob from '../hooks/useJob.js';

export default function RecordDetail({ layer, recordKey, onBack, onOpen, onChanged }) {
  const [detail, setDetail] = useState(null), [baseline, setBaseline] = useState(null), [recipeDetail, setRecipeDetail] = useState(null);
  const [error, setError] = useState(''), [notice, setNotice] = useState(''), [loading, setLoading] = useState(true), [busy, setBusy] = useState(false);
  const [node, setNode] = useState(null), [nodeValue, setNodeValue] = useState(''), [raw, setRaw] = useState(''), [rawType, setRawType] = useState('text'), [refined, setRefined] = useState(null);
  const [activeTab, setActiveTab] = useState('main'), [confirmSave, setConfirmSave] = useState(false), [archiveModal, setArchiveModal] = useState(false), [reason, setReason] = useState(''), [dependencies, setDependencies] = useState(null);
  const [comparison, setComparison] = useState(null), [related, setRelated] = useState([]);
  const [refinementVersions, setRefinementVersions] = useState(null);
  const summary = detail?.summary;
  const graph = useMemo(() => layer === 'process' ? processGraph(detail?.payload) : layer === 'device' ? deviceGraph(detail?.payload) : null, [detail, layer]);
  const historical = Boolean(detail && detail.summary.revision !== baseline?.revision);
  const archived = Boolean(detail?.archived || detail?.summary.archived || recipeDetail?.deleted);
  const allowed = !historical && !archived && detail?.summary.revision_status === 'valid';
  const dirty = detail && (layer === 'raw' ? raw !== (typeof detail.payload === 'string' ? detail.payload : pretty(detail.payload)) : layer === 'refined' ? JSON.stringify(refined) !== JSON.stringify(detail.payload) : node && nodeValue !== node.value);
  useEffect(() => { const listener = e => { if (dirty) { e.preventDefault(); e.returnValue = ''; } }; window.addEventListener('beforeunload', listener); return () => window.removeEventListener('beforeunload', listener); }, [dirty]);
  useEffect(() => {
    const listener = event => { if (dirty && !window.confirm('存在未保存修改，确定离开当前记录？')) event.preventDefault(); };
    window.addEventListener('ckbms:before-navigate', listener);
    return () => window.removeEventListener('ckbms:before-navigate', listener);
  }, [dirty]);
  async function load(key = recordKey, keepBaseline = false) {
    setLoading(true); setError('');
    try {
      const value = await record(key); setDetail(value); setNode(null); setNodeValue(''); setComparison(null);
      if (!keepBaseline) {
        const current = await allRecords({ layer, recipe_id: value.summary.recipe_id, state: 'all' });
        setBaseline(current.items.find(item => item.asset_id === value.summary.asset_id) || value.summary);
      }
      setRaw(typeof value.payload === 'string' ? value.payload : pretty(value.payload)); setRawType(typeof value.payload === 'string' ? 'text' : 'structured_json'); setRefined(clone(value.payload));
      try { setRecipeDetail(await recipe(value.summary.recipe_id)); } catch { setRecipeDetail(null); }
    } catch (e) { setError(e.message); } finally { setLoading(false); }
  }
  useEffect(() => { load(); }, [recordKey]);
  const jobs = useJob(async result => {
    if (['MISS', 'HIT', 'ok'].includes(result?.status)) {
      const current = await allRecords({ layer, recipe_id: summary.recipe_id, state: 'all' }); const row = current.items.find(item => item.asset_id === summary.asset_id);
      if (row) { await load(row.key); onChanged(); setNotice('已重新读取保存后的修订。'); } else setNotice('任务完成，请重新查询资产版本。');
    } else setError(result?.status === 'pending_review' ? '结果进入人工审核，尚未生效；草稿已保留。' : result?.message || result?.failure?.error_message || '保存未成功，草稿已保留。');
  });
  const activeJob = ['queued', 'running'].includes(jobs.task?.status);
  async function save() {
    setBusy(true); setError(''); setConfirmSave(false);
    try {
      if (layer === 'raw') {
        const result = await editRecord(summary.key, { base_revision: summary.revision, changes: { raw_content: inputPayload(raw, rawType), input_type: rawType }, reason });
        await load(result.key); onChanged(); setNotice(`原始菜谱已保存到数据库，当前修订 r${result.revision}`);
      } else if (layer === 'refined') {
        const result = await saveManualRefinement(summary.recipe_id, refined, detail.refinement_head_revision ?? null, detail.refinement?.source_revision ?? summary.revision);
        await load(result.key); onChanged(); setNotice('人工精细化修订已保存，自动任务不会覆盖。');
      } else {
        if (!node?.editable) throw new Error('请选择后端允许编辑的节点。');
        const changes = layer === 'process' ? { description: nodeValue } : { value: { instruction: nodeValue } };
        const result = await editRecord(summary.key, { base_revision: summary.revision, selector: node.selector, changes, reason: reason || 'CKBMS 人工修订' });
        await load(result.key); onChanged(); setNotice(`已保存并重新读取修订 r${result.revision}`);
      }
    } catch (e) { setError(`${e.status === 409 ? '版本或依赖冲突，草稿已保留。' : ''}${e.message}`); } finally { setBusy(false); }
  }
  async function checkArchive() {
    setError(''); setBusy(true);
    try { setDependencies(await impact(summary.key)); setArchiveModal(true); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function archive() {
    setBusy(true); setError('');
    try { if (layer === 'raw') await deleteRecipe(summary.recipe_id, reason); else await archiveRecord(summary, reason); setArchiveModal(false); await load(summary.key); onChanged(); setNotice('记录已归档，历史资产保留。'); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function restore() {
    setBusy(true); setError('');
    try { if (recipeDetail?.deleted && layer !== 'raw') throw new Error('整道菜已删除，请先在原始菜谱回收站恢复整菜。'); if (layer === 'raw') await restoreRecipe(summary.recipe_id); else await restoreRecord(summary.key); await load(summary.key); onChanged(); setNotice('归档已恢复，未提升历史版本。'); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function relatedData() {
    setBusy(true); setError('');
    try { const values = await Promise.all(Object.keys(LAYERS).map(type => allRecords({ layer: type, recipe_id: summary.recipe_id, state: 'all' }))); setRelated(values.flatMap(value => value.items)); setActiveTab('related'); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function compare(version) {
    try { const independent = layer === 'refined' && summary.asset_id.startsWith('refined:'); const kind = independent ? 'refined' : ['raw', 'refined'].includes(layer) ? 'recipe' : layer === 'process' ? 'process' : 'artifact'; const result = await readAsset(kind, summary.asset_id, version); const value = !independent && ['raw', 'refined'].includes(layer) ? result.payload[layer] : result.payload; setComparison({ revision: version, rows: diffFields(value, detail.payload) }); } catch (e) { setError(e.message); }
  }
  const canEditRecipe = layer === 'raw' || (layer === 'refined' && summary?.asset_id.startsWith('refined:')) ? !historical && !archived && Boolean(detail) : allowed && recipeDetail?.editable?.[layer];
  const canSave = !loading && !activeJob && !busy && (['raw', 'refined'].includes(layer) || allowed) && (['raw', 'refined'].includes(layer) ? canEditRecipe : node?.editable) && dirty && jobs.task?.status !== 'disconnected';
  if (!detail) return <Card loading={loading}><Alert type="error" title={error || '正在读取资产'} action={<Button onClick={() => load()}>重试</Button>}/><Button onClick={onBack}>返回列表</Button></Card>;
  const selectNode = item => { if (dirty && !window.confirm('当前节点有未保存修改，确定切换节点？')) return; setNode(item); setNodeValue(item.value ?? ''); };
  const main = layer === 'process' || layer === 'device' ? <div className="process-workspace">{layer === 'process' ? <section><h3>工艺步骤</h3><Table rowKey="id" dataSource={graph.nodes} pagination={false} scroll={{ x: 600 }} columns={[
      { title: '层级', dataIndex: 'type', width: 80 },
      { title: '工艺名称', dataIndex: 'label' },
      { title: '阶段描述', dataIndex: 'value', render: value => value || '—' },
      { title: '操作', render: (_, item) => <Button type="link" onClick={() => selectNode(item)}>{node?.id === item.id ? '当前步骤' : '查看步骤'}</Button> },
    ]}/></section> : <GraphViewer graph={graph} selected={node} onSelect={selectNode} title={summary.display_name ? summary.display_name + '工艺图谱' : LAYERS[layer] + '图谱'}/>}<aside className="node-panel"><h3>{layer === 'process' ? '工艺步骤详情' : '节点属性'}</h3>{node ? <><Tag>{node.type}</Tag><h4>{node.label}</h4><div className="small-id">{node.id}</div>{node.group && <p className="muted">{node.group}</p>}
    {node.editable && allowed ? <><label className="field-label">{layer === 'process' ? '阶段描述' : '操作说明'}</label><Input.TextArea aria-label="节点属性值" rows={5} value={nodeValue} onChange={e => setNodeValue(e.target.value)}/><label className="field-label">修改原因</label><Input value={reason} onChange={e => setReason(e.target.value)}/><Button className="section-gap" type="primary" icon={<SaveOutlined/>} disabled={!canSave} onClick={() => setConfirmSave(true)}>保存节点修订</Button></> : <Alert className="section-gap" type="info" title="只读节点" description={layer === 'device' && summary.device_id === 'btbu_robot' ? `当前后端未提供${summary.display_name}参数级校验与审核失效能力，保留调用查看；不提交任意调用字符串。` : '历史、已归档或未核实字段只读。'}/>}
    <details className="section-gap"><summary>{layer === 'process' ? '完整步骤字段' : '完整节点字段'}</summary><JsonViewer value={node.raw}/></details></> : <div className="node-placeholder"><span>↖</span><p>{layer === 'process' ? '选择工艺步骤' : '点击图谱中的节点'}</p><small>查看字段、来源及可编辑属性</small></div>}
    {graph.unresolved?.length > 0 && <Alert type="warning" title={`${graph.unresolved.length} 条依赖无法唯一解析`} description="保留原字段，不推测连线。"/>}</aside></div> : layer === 'raw' ? <div className="recipe-editor"><Alert type="info" title="编辑后点击保存，原始菜谱将直接写入数据库并保留修订历史。"/><label className="field-label">原文格式</label><Select value={rawType} onChange={setRawType} disabled={!canEditRecipe} options={[{ value: 'text', label: '文本' }, { value: 'markdown', label: 'Markdown' }, { value: 'structured_json', label: '结构化 JSON' }]}/><Input.TextArea className="section-gap" aria-label="菜谱原文" rows={18} value={raw} onChange={e => setRaw(e.target.value)} readOnly={!canEditRecipe}/></div> : <div className="refined-editor"><section><h3>原始菜谱对照</h3><JsonViewer value={recipeDetail?.layers?.raw}/></section><section><h3>精细化内容</h3><label className="field-label">菜谱名称</label><Input value={refined?.name || ''} onChange={e => setRefined({ ...refined, name: e.target.value })} readOnly={!canEditRecipe}/><h4>食材与用量</h4><Table size="small" pagination={false} dataSource={(refined?.ingredients || []).map((item, index) => ({ item, index }))} rowKey="index" columns={[
      { title: '食材', render: (_, row) => typeof row.item === 'object' && row.item ? <Input aria-label={`食材名称${row.index}`} value={row.item.name ?? ''} readOnly={!canEditRecipe} onChange={e => { const next = clone(refined); next.ingredients[row.index].name = e.target.value; setRefined(next); }}/> : <Input value={String(row.item)} readOnly={!canEditRecipe} onChange={e => { const next = clone(refined); next.ingredients[row.index] = e.target.value; setRefined(next); }}/> },
      { title: '用量', render: (_, row) => typeof row.item === 'object' && row.item ? <InputNumber aria-label={`食材用量${row.index}`} value={row.item.amount} disabled={!canEditRecipe} onChange={amount => { const next = clone(refined); next.ingredients[row.index].amount = amount; setRefined(next); }}/> : '—' },
      { title: '单位', render: (_, row) => typeof row.item === 'object' && row.item ? <Input value={row.item.unit ?? ''} readOnly={!canEditRecipe} onChange={e => { const next = clone(refined); next.ingredients[row.index].unit = e.target.value; setRefined(next); }}/> : '—' },
    ]}/><h4>烹饪步骤</h4>{(refined?.steps || []).map((step, index) => <div className="step-edit" key={index}><b>{index + 1}</b><Input.TextArea rows={2} value={typeof step === 'string' ? step : step.name ?? step.instruction ?? ''} readOnly={!canEditRecipe} onChange={e => { const next = clone(refined); next.steps[index] = typeof step === 'string' ? e.target.value : { ...step, [Object.hasOwn(step, 'instruction') ? 'instruction' : 'name']: e.target.value }; setRefined(next); }}/></div>)}</section></div>;
  return <><div className="detail-navigation"><Button icon={<ArrowLeftOutlined/>} onClick={onBack}>返回列表</Button><span>{LAYERS[layer]} / 资产详情</span></div>
    <div className="page-heading"><div><span className="eyebrow">ASSET DETAIL</span><h1>{displayName(summary)}</h1><div className="detail-tags"><Tag>r{summary.revision}</Tag><StatusTag value={summary.revision_status}/>{historical && <Tag color="orange">历史版本 · 只读</Tag>}{archived && <Tag>已归档</Tag>}{summary.device_id && <Tag>{summary.display_name || '未知设备'}</Tag>}</div></div><Space wrap><Button icon={<ReloadOutlined/>} onClick={() => { if (!dirty || window.confirm('重读会放弃草稿，确定继续？')) load(summary.key, true); }}>重新读取</Button><Button onClick={relatedData}>关联数据</Button>{archived ? <Button onClick={restore} loading={busy}>恢复记录</Button> : !historical && !summary.asset_id.startsWith('refined:') && <Button danger onClick={checkArchive} disabled={busy || activeJob}>{layer === 'raw' ? '整菜删除' : '独立归档'}</Button>}{['raw', 'refined'].includes(layer) && <Button type="primary" icon={<SaveOutlined/>} disabled={!canSave} loading={busy} onClick={() => layer === 'raw' ? save() : setConfirmSave(true)}>保存修改</Button>}</Space></div>
    <Card className="identity-card"><Descriptions size="small" column={{ xs: 1, sm: 2, xl: 3 }} items={[{ key: 'id', label: '菜谱编号', children: summary.recipe_id }, { key: 'asset', label: '资产编号', children: summary.asset_id }, { key: 'source', label: '来源状态', children: <StatusTag value={summary.source_status}/> }]}/></Card>
    {error && <Alert className="section-gap" type="error" showIcon title={error}/>}{notice && <Alert className="section-gap" type="success" title={notice} closable/>}
    {layer === 'refined' && <Card className="section-gap" title="精细化生成与人工修订"><Button onClick={async () => { try { setRefinementVersions(await refinementHistory(summary.recipe_id)); } catch (e) { setError(e.message); } }}>查看全部版本与候选修订</Button>{refinementVersions && <Table rowKey="revision" dataSource={refinementVersions.history} pagination={{ pageSize: 5 }} columns={[{ title: '精细化版本', dataIndex: 'revision' }, { title: '来源版本', dataIndex: 'source_revision' }, { title: '生成方式', render: (_, r) => <StatusTag value={r.method}/> }, { title: '生成时间', render: (_, r) => new Date(r.created_at * 1000).toLocaleString('zh-CN') }, { title: '操作', render: (_, r) => <Space><Button onClick={() => setComparison({ revision: r.revision, rows: diffFields(r.value, detail.payload) })}>查看差异</Button>{Boolean(r.candidate) && <Button onClick={async () => { try { await adoptRefinement(summary.recipe_id, r.revision); await load(`refined|refined:${summary.recipe_id}|${r.revision}`); setRefinementVersions(await refinementHistory(summary.recipe_id)); onChanged(); } catch (e) { setError(e.message); } }}>确认采用</Button>}</Space> }]}/>}</Card>}
    {!canEditRecipe && ['raw', 'refined'].includes(layer) && <Alert className="section-gap" type="info" title="当前记录不可编辑" description="可能为历史版本、已删除或已归档记录，或缺少可核验的精细化来源。查看模式保留原文。"/>}
    {jobs.task && <Alert className="section-gap" type={jobs.error ? 'warning' : 'info'} title={`异步任务：${jobs.task.status}`} description={jobs.error || `任务编号 ${jobs.task.id}，成功后自动重读修订。`} action={jobs.task.status === 'disconnected' && <Button onClick={jobs.retry}>重查任务</Button>}/>}
    <Card className="section-gap detail-card" loading={loading}><Tabs activeKey={activeTab} onChange={setActiveTab} items={[
      { key: 'main', label: layer === 'process' ? '工艺内容与编辑' : ['raw', 'refined'].includes(layer) ? '内容与编辑' : '工艺图谱', children: main },
      { key: 'json', label: '原始 JSON（只读）', children: <JsonViewer value={detail.payload}/> },
      { key: 'history', label: `修订历史 (${detail.history?.length || 0})`, children: <><Table dataSource={detail.history || []} rowKey="revision" pagination={false} columns={[{ title: '修订', render: (_, row) => `r${row.revision}` }, { title: '状态', render: (_, row) => <StatusTag value={row.status}/> }, { title: '创建时间', render: (_, row) => new Date(row.created_at).toLocaleString('zh-CN') }, { title: '操作', render: (_, row) => <Space><Button type="link" onClick={() => { if (!dirty || window.confirm('放弃未保存修改并切换修订？')) load(row.key, true); }}>查看此版</Button><Button type="link" onClick={() => compare(row.revision)}>与当前查看版比较</Button></Space> }]}/>{comparison && <><h3>r{comparison.revision} → r{summary.revision} 字段差异</h3><Table size="small" pagination={false} rowKey="path" dataSource={comparison.rows} columns={[{ title: '字段', dataIndex: 'path' }, { title: '旧值', render: (_, row) => <code>{pretty(row.before)}</code> }, { title: '新值', render: (_, row) => <code>{pretty(row.after)}</code> }]}/></>}</> },
      { key: 'related', label: '来源与关联', children: <><h3>生成来源</h3><JsonViewer value={detail.sources}/><Button onClick={relatedData}>查询同菜全部资产</Button><Table rowKey="key" dataSource={related} pagination={false} columns={[{ title: '层', render: (_, row) => row.display_name || LAYERS[row.layer] }, { title: '资产', dataIndex: 'asset_id' }, { title: '版本', dataIndex: 'revision' }, { title: '操作', render: (_, row) => <Button type="link" onClick={() => onOpen(row.layer, row.key)}>查看</Button> }]}/></> },
      ...(layer === 'device' ? [{ key: 'calls', label: '步骤与告警', children: <><Table rowKey="id" dataSource={graph.nodes} columns={[{ title: '步骤标识', dataIndex: 'id' }, { title: '类型', dataIndex: 'type' }, { title: '说明 / 调用原文', dataIndex: 'label' }]}/><JsonViewer value={graph.warnings}/></> }] : []),
    ]}/></Card>
    <Modal title="确认保存修订" open={confirmSave} onCancel={() => setConfirmSave(false)} onOk={save} confirmLoading={busy}><p>保存将追加版本，保留原修订。仅提交允许字段。</p><JsonViewer value={['raw', 'refined'].includes(layer) ? layer === 'raw' ? { before: detail.payload, after: raw } : diffFields(detail.payload, refined) : { selector: node?.selector, before: node?.value, after: nodeValue }}/><label className="field-label">修改原因</label><Input value={reason} onChange={e => setReason(e.target.value)}/></Modal>
    <Modal title={layer === 'raw' ? '整道菜移入回收站' : '独立归档当前修订'} open={archiveModal} onCancel={() => setArchiveModal(false)} onOk={archive} okButtonProps={{ danger: true, disabled: dependencies?.allowed === false }} confirmLoading={busy}><Alert type="warning" title={layer === 'raw' ? '原始菜谱及关联视图将隐藏，原有工艺、设备文件和历史 JSON 保留。' : '仅停用选定层和修订，其他设备与上游菜谱保留。'}/><p>活动任务：{dependencies?.active_tasks?.length || 0} · 关联引用：{dependencies?.references?.length || 0}</p>{dependencies?.allowed === false && <Alert type="error" title="存在活动任务，禁止归档"/>}<JsonViewer value={dependencies?.references}/><label className="field-label">删除 / 归档原因</label><Input value={reason} onChange={e => setReason(e.target.value)}/></Modal>
  </>;
}
