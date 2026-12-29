import React, { useEffect, useState } from 'react';
import { Alert, Button, Card, Col, Progress, Row, Skeleton, Table } from 'antd';
import { refinementSummary } from '../api/recipes.js';
import { ArrowRightOutlined, DatabaseOutlined, ReloadOutlined } from '@ant-design/icons';
import { allRecords } from '../api/knowledgeBase.js';
import { LAYERS, displayName } from '../utils/data.js';
import StatusTag from '../components/StatusTag.jsx';

export default function Dashboard({ catalogue, onNavigate, connected }) {
  const [data, setData] = useState(null), [error, setError] = useState(''), [loading, setLoading] = useState(true);
  const [refinement, setRefinement] = useState(null);
  async function load() {
    setLoading(true); setError('');
    try { const [values, summary] = await Promise.all([Promise.all(Object.keys(LAYERS).map(layer => allRecords({ layer, state: 'current' }))), refinementSummary()]); setData(Object.fromEntries(Object.keys(LAYERS).map((key, i) => [key, values[i]]))); setRefinement(summary); }
    catch (e) { setError(e.message); } finally { setLoading(false); }
  }
  useEffect(() => { load(); const timer = setInterval(load, 10000); return () => clearInterval(timer); }, []);
  const distribution = new Map(Object.entries(catalogue).map(([id, spec]) => [id, { id, name: spec.display_name, count: 0 }]));
  for (const row of data?.device.items || []) {
    const id = row.device_id;
    if (!distribution.has(id)) distribution.set(id, { id, name: row.display_name || '未知设备', count: 0 });
    distribution.get(id).count++;
  }
  const devices = [...distribution.values()];
  return <><div className="page-heading"><div><span className="eyebrow">DATABASE WORKSPACE</span><h1>数据总览</h1><p>从统一资产注册表读取菜谱、工艺与设备数据。</p></div><Button icon={<ReloadOutlined/>} onClick={load} loading={loading}>刷新数据</Button></div>
    {error && <Alert type="error" title={error} showIcon action={<Button onClick={load}>重试</Button>}/>}
    {refinement && <Card className="section-bottom" title="原始菜谱自动精细化进度"><Row gutter={[16, 16]}>{[['total', '有效原始菜谱'], ['succeeded', '已完成'], ['pending', '等待处理'], ['running', '处理中'], ['failed', '失败'], ['stale', '待更新'], ['missing', '缺失'], ['needs_review', '来源待核验']].map(([key, name]) => <Col key={key}><span>{name}：</span><b>{refinement[key]}</b></Col>)}</Row><Progress percent={refinement.completion_rate}/><p className="muted">以同一核心范围中有原始内容、未归档的菜谱为分母；只将来源内容哈希匹配的有效精细化计为完成。</p></Card>}
    <Row gutter={[18, 18]} className="metric-grid">{Object.entries(LAYERS).map(([key, title], i) => <Col xs={24} sm={12} xl={6} key={key}><button className="metric-card" onClick={() => onNavigate(key)}><div><span>{title}</span><DatabaseOutlined/></div>{loading ? <Skeleton.Input active/> : <strong>{data?.[key]?.total ?? '—'}<small>条当前记录</small></strong>}<footer><i style={{ background: ['#1a8c86', '#477bb0', '#c1934e', '#708e7a'][i] }}/>来自知识库查询接口<ArrowRightOutlined/></footer></button></Col>)}</Row>
    <Row gutter={[18, 18]} className="section-gap"><Col xs={24} xl={15}><Card title="设备工艺分布" extra={<span className="muted">已排除旧版图谱资产</span>}><div className="device-distribution">{devices.map(device => <div key={device.id}><span>{device.name}</span><div className="distribution-track"><i style={{ width: data?.device.total ? `${(device.count / data.device.total) * 100}%` : '0%' }}/></div><b>{device.count ?? '—'}</b></div>)}</div><p className="muted">按后端返回的 device_id 分类统计，不将 artifact 总量视为设备文件数。</p></Card></Col><Col xs={24} xl={9}><Card title="数据服务"><div className="service-state"><span className={`large-dot ${connected ? 'online' : ''}`}/><div><b>{connected ? '业务后端连接正常' : '等待连接业务后端'}</b><small>前端通过 /api 代理访问统一后端</small></div></div><dl className="facts"><dt>本地资产</dt><dd>沿用原 SQLite 与 JSON</dd><dt>Neo4j 实例</dt><dd>未实时核验</dd><dt>历史版本总数</dt><dd>暂不可用</dd><dt>图谱总数 / 归档总数</dt><dd>暂不可用</dd></dl></Card></Col></Row>
    <Card className="section-gap" title="当前标准工艺" extra={<Button type="link" onClick={() => onNavigate('process')}>查看全部 <ArrowRightOutlined/></Button>}><Table size="middle" rowKey="key" dataSource={data?.process.items.slice(0, 5) || []} loading={loading} pagination={false} columns={[{ title: '菜谱名称', render: (_, row) => displayName(row) }, { title: '资产编号', dataIndex: 'asset_id', ellipsis: true }, { title: '版本', render: (_, row) => `r${row.revision}` }, { title: '状态', render: (_, row) => <StatusTag value={row.revision_status}/> }]}/></Card>
    <Alert className="section-gap" type="info" showIcon title="最近人工修改记录暂不可用" description="现有 API 未提供全库审计事件、全部历史修订和精确归档总数。系统保留空状态，不用当前记录或浏览器缓存推测这些统计。"/>
  </>;
}
