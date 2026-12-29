import React, { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Input, Modal, Select, Space, Table, Tag } from 'antd';
import { PlusOutlined, ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import { allRecords, records } from '../api/knowledgeBase.js';
import { recipes, retryRefinement, scanRefinement } from '../api/recipes.js';
import { displayName, LAYERS } from '../utils/data.js';
import RecipeEditor from '../components/RecipeEditor.jsx';
import StatusTag from '../components/StatusTag.jsx';

export default function Records({ catalogue, layer, onOpen, refreshToken }) {
  const [filters, setFilters] = useState({ q: '', device_id: '', category: '', tag: '', state: 'current' }), [applied, setApplied] = useState(filters);
  const [page, setPage] = useState(1), [data, setData] = useState({ items: [], total: 0 }), [meta, setMeta] = useState([]);
  const [loading, setLoading] = useState(false), [error, setError] = useState(''), [createOpen, setCreateOpen] = useState(false), [reload, setReload] = useState(0);
  const [preview, setPreview] = useState(null), [taskBusy, setTaskBusy] = useState(false);
  async function retry(id) { setTaskBusy(true); try { await retryRefinement(id); setReload(n => n + 1); } catch (e) { setError(e.message); } finally { setTaskBusy(false); } }
  async function scan(apply = false) { setTaskBusy(true); try { const result = await scanRefinement(apply); setPreview(apply ? null : result); setReload(n => n + 1); } catch (e) { setError(e.message); } finally { setTaskBusy(false); } }
  useEffect(() => { const timer = setInterval(() => setReload(n => n + 1), 10000); return () => clearInterval(timer); }, []);
  useEffect(() => { let active = true; recipes({ include_deleted: true }).then(rows => { if (active) setMeta(rows); }).catch(() => {}); return () => { active = false; }; }, [reload, refreshToken]);
  useEffect(() => {
    let active = true; setLoading(true); setError('');
    async function load() {
      try {
        let result;
        if (applied.category || applied.tag) {
          result = await allRecords({ layer, state: applied.state, q: applied.q, device_id: applied.device_id, refinement_state: applied.refinement_state });
          const matching = await recipes({ category: applied.category, tag: applied.tag, include_deleted: true });
          const ids = new Set(matching.map(row => row.recipe_id)); const items = result.items.filter(row => ids.has(row.recipe_id));
          result = { ...result, total: items.length, items: items.slice((page - 1) * 12, page * 12) };
        } else result = await records({ layer, ...applied, page, page_size: 12 });
        if (active) setData(result);
      } catch (e) { if (active) { setError(e.message); setData({ items: [], total: 0 }); } } finally { if (active) setLoading(false); }
    }
    load(); return () => { active = false; };
  }, [layer, applied, page, reload, refreshToken]);
  const metadata = useMemo(() => new Map(meta.map(row => [row.recipe_id, row])), [meta]);
  const categories = [...new Set(meta.map(row => row.category).filter(Boolean))];
  const tags = [...new Set(meta.flatMap(row => row.tags || []))];
  const search = () => { setPage(1); setApplied({ ...filters }); };
  return <><div className="page-heading"><div><span className="eyebrow">{layer === 'device' ? 'DEVICE ARTIFACTS' : 'KNOWLEDGE RECORDS'}</span><h1>{LAYERS[layer]}管理</h1><p>{layer === 'raw' ? '维护菜谱原文，查看同一道菜的全部关联资产。' : '查询已有生成记录，保留来源、历史与独立归档状态。'}</p></div><Space><Button icon={<ReloadOutlined/>} onClick={() => setReload(n => n + 1)}>刷新</Button>{layer === 'raw' && <Button type="primary" icon={<PlusOutlined/>} onClick={() => setCreateOpen(true)}>新增菜谱</Button>}</Space></div>
    <Card className="record-card"><div className="filter-bar"><Input aria-label="搜索菜名或编号" prefix={<SearchOutlined/>} placeholder="搜索菜名、编号、资产 ID" value={filters.q} onChange={e => setFilters({ ...filters, q: e.target.value })} onPressEnter={search} allowClear/>
      {layer === 'raw' && <><Select aria-label="精细化状态" value={filters.refinement_state || ''} onChange={refinement_state => setFilters({ ...filters, refinement_state })} options={[{ value: '', label: '全部精细化状态' }, ...['missing', 'pending', 'running', 'succeeded', 'failed', 'stale', 'cancelled', 'needs_review'].map(value => ({ value, label: <StatusTag value={value}/> }))]}/><Button loading={taskBusy} onClick={() => scan()}>预览批量补齐</Button></>}
      {layer === 'device' ? <Select style={{ minWidth: 175 }} aria-label="设备类型" value={filters.device_id} onChange={device_id => setFilters({ ...filters, device_id })} options={[{ value: '', label: '全部设备' }, ...Object.entries(catalogue).map(([value, spec]) => ({ value, label: spec.display_name }))]}/> : <><Select aria-label="分类筛选" value={filters.category} onChange={category => setFilters({ ...filters, category })} options={[{ value: '', label: '全部分类' }, ...categories.map(value => ({ value, label: value }))]}/><Select aria-label="标签筛选" value={filters.tag} onChange={tag => setFilters({ ...filters, tag })} options={[{ value: '', label: '全部标签' }, ...tags.map(value => ({ value, label: value }))]}/></>}
      <Select aria-label="记录状态" value={filters.state} onChange={state => setFilters({ ...filters, state })} options={[{ value: 'current', label: '当前记录' }, { value: 'archived', label: '已归档' }, { value: 'all', label: '全部当前资产' }]}/><Button type="primary" onClick={search}>查询</Button><Button onClick={() => { const cleared = { q: '', category: '', tag: '', device_id: '', state: 'current' }; setFilters(cleared); setApplied(cleared); setPage(1); }}>清空</Button></div>
      {error && <Alert type="error" showIcon title={error} action={<Button onClick={() => setReload(n => n + 1)}>重试</Button>}/>}
      <Table rowKey="key" loading={loading} dataSource={data.items} scroll={{ x: 950 }} pagination={{ current: page, pageSize: 12, total: data.total, onChange: setPage, showSizeChanger: false, showTotal: total => `共 ${total} 条记录` }} columns={[
        { title: '菜谱名称', width: 215, render: (_, row) => <div className="record-name"><span className={`record-icon ${layer}`}>{LAYERS[layer].slice(0, 1)}</span><div><button className="table-link" onClick={() => onOpen(layer, row.key)}>{displayName(row)}</button><small>{metadata.get(row.recipe_id)?.category || '未分类'}</small></div></div> },
        { title: '编号 / 资产', dataIndex: 'asset_id', ellipsis: true, render: (value, row) => <span title={value} className="asset-id">{row.recipe_id}<small>{value}</small></span> },
        ...(['raw', 'refined'].includes(layer) ? [
          { title: '精细化状态', width: 130, render: (_, row) => <StatusTag value={row.refinement_state}/> },
          { title: '精细化版本 / 完成时间', width: 180, render: (_, row) => <>{row.refinement_revision ? `r${row.refinement_revision}` : '—'}<small>{row.refinement_finished_at ? new Date(row.refinement_finished_at * 1000).toLocaleString('zh-CN') : ''}</small></> },
          ...(layer === 'refined' ? [{ title: '来源版本 / 生成方式', width: 170, render: (_, row) => <><span>原始菜谱 r{row.refinement_source_revision || '—'}</span><StatusTag value={row.refinement_method}/></> }] : []),
          { title: '精细化操作', width: 230, render: (_, row) => <Space wrap>{layer === 'raw' && row.refined_key && <Button type="link" onClick={() => onOpen('refined', encodeURIComponent(row.refined_key))}>查看精细化</Button>}{layer === 'refined' && <Button type="link" onClick={async () => { try { const result = await records({ layer: 'raw', recipe_id: row.recipe_id }); if (result.items[0]) onOpen('raw', result.items[0].key); } catch (e) { setError(e.message); } }}>查看原始菜谱</Button>}<Button type="link" disabled={taskBusy} onClick={() => retry(row.recipe_id)}>重新精细化</Button>{row.refinement_error && <Button type="link" onClick={() => Modal.info({ title: '失败原因', content: row.refinement_error })}>失败原因</Button>}</Space> },
        ] : []),
        ...(layer === 'device' ? [{ title: '设备', width: 190, render: (_, row) => <span className="device-label">{row.display_name || "未知设备"}</span> }] : []),
        { title: '修订', width: 80, render: (_, row) => <Tag>r{row.revision}</Tag> }, { title: '版本状态', width: 115, render: (_, row) => row.archived ? <Tag>已归档</Tag> : <StatusTag value={row.revision_status}/> },
        { title: '来源状态', width: 115, render: (_, row) => <StatusTag value={row.source_status}/> }, { title: '操作', width: 110, fixed: 'right', render: (_, row) => <Button type="link" onClick={() => onOpen(layer, row.key)}>查看详情</Button> },
      ]}/>
    </Card>
    <RecipeEditor open={createOpen} onClose={() => setCreateOpen(false)} onSaved={() => setReload(n => n + 1)}/>
    <Modal title="核心业务菜谱补齐预览" open={Boolean(preview)} onCancel={() => setPreview(null)} onOk={() => scan(true)} confirmLoading={taskBusy} okText="确认范围并登记任务"><p>只扫描当前核心范围。缺少可靠来源关系的历史结果保留待核验；后台 worker 启动后任务可能调用已配置模型。</p>{preview && <><pre>{JSON.stringify(preview.counts, null, 2)}</pre><Table size="small" rowKey="recipe_id" pagination={{ pageSize: 5 }} dataSource={preview.items} columns={[{ title: '菜谱编号', dataIndex: 'recipe_id' }, { title: '补齐状态', dataIndex: 'category' }]}/></>}</Modal>
  </>;
}
