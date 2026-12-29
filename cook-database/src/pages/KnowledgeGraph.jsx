import React, { useEffect, useRef, useState } from 'react';
import { Alert, Button, Card, Input, Table, Tag } from 'antd';
import { ArrowLeftOutlined, ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import { graphRecords, graphVersions, readGraphAsset } from '../api/graphs.js';
import { decodeGraph } from '../utils/graphs.js';
import { displayName } from '../utils/data.js';
import GraphViewer from '../components/GraphViewer.jsx';
import JsonViewer from '../components/JsonViewer.jsx';
import StatusTag from '../components/StatusTag.jsx';

export default function KnowledgeGraph() {
  const [rows, setRows] = useState([]), [selected, setSelected] = useState(null), [data, setData] = useState(null), [sourceIndex, setSourceIndex] = useState(0);
  const [query, setQuery] = useState(''), [applied, setApplied] = useState(''), [page, setPage] = useState(1), [reload, setReload] = useState(0);
  const [listLoading, setListLoading] = useState(false), [listError, setListError] = useState('');
  const [total, setTotal] = useState(0);
  const requestId = useRef(0);
  const [graph, setGraph] = useState(null), [node, setNode] = useState(null), [error, setError] = useState(''), [loading, setLoading] = useState(false);
  useEffect(() => {
    let active = true; setListLoading(true); setListError('');
    graphRecords({ page, page_size: 12, q: applied }).then(result => {
      if (active) { setRows(result.items); setTotal(result.total); }
    }).catch(e => { if (active) { setListError(e.message); setRows([]); setTotal(0); } }).finally(() => { if (active) setListLoading(false); });
    return () => { active = false; };
  }, [applied, page, reload]);
  useEffect(() => () => { requestId.current++; }, []);
  async function load(row = selected) {
    if (!row) return;
    const token = ++requestId.current;
    setSelected(row); setLoading(true); setError(''); setGraph(null); setNode(null); setData(null);
    try {
      const value = await graphVersions(row.asset_id);
      if (token !== requestId.current) return;
      setData(value); setSourceIndex(0);
      if (value.sources.length) {
        const next = decodeGraph(await readGraphAsset(value.sources[0]));
        if (token === requestId.current) setGraph(next);
      }
    } catch (e) { if (token === requestId.current) setError(e.message); }
    finally { if (token === requestId.current) setLoading(false); }
  }
  async function changeSource(index) {
    const token = ++requestId.current;
    setSourceIndex(index); setLoading(true); setError(''); setNode(null); setGraph(null);
    try { const next = decodeGraph(await readGraphAsset(data.sources[index])); if (token === requestId.current) setGraph(next); }
    catch (e) { if (token === requestId.current) setError(e.message); }
    finally { if (token === requestId.current) setLoading(false); }
  }
  const search = () => { setPage(1); setApplied(query.trim()); setReload(n => n + 1); };
  return <><div className="page-heading"><div><span className="eyebrow">KNOWLEDGE GRAPH EXPLORER</span><h1>知识图谱管理</h1><p>从已保存的图谱资产读取节点和关系，保留来源版本。</p></div><Tag color="cyan">只读浏览</Tag></div>
    {!selected ? <Card className="record-card"><div className="filter-bar"><Input aria-label="搜索图谱菜名或编号" prefix={<SearchOutlined/>} placeholder="搜索菜名、菜谱编号、资产 ID" value={query} onChange={e => setQuery(e.target.value)} onPressEnter={search} allowClear/><Button type="primary" onClick={search}>查询</Button><Button onClick={() => { setQuery(''); setApplied(''); setPage(1); setReload(n => n + 1); }}>清空</Button><Button icon={<ReloadOutlined/>} onClick={() => setReload(n => n + 1)}>刷新</Button></div>
      {listError && <Alert type="error" title={listError} action={<Button onClick={() => setReload(n => n + 1)}>重试</Button>}/>}
      <Table rowKey="asset_id" loading={listLoading} dataSource={rows} scroll={{ x: 950 }} locale={{ emptyText: '暂无已存储的图谱资产' }} pagination={{ current: page, pageSize: 12, total, showSizeChanger: false, onChange: setPage, showTotal: total => `共 ${total} 条图谱资产` }} columns={[
        { title: '菜谱名称', render: (_, row) => <button className="table-link" onClick={() => load(row)}>{displayName(row)}</button> },
        { title: '菜谱编号', dataIndex: 'recipe_id' },
        { title: '图谱资产编号', dataIndex: 'asset_id', ellipsis: true },
        { title: '图谱类型', render: (_, row) => row.graph_category === 'structured_graph' ? '分层图谱' : '语义图谱' },
        { title: '版本数', dataIndex: 'version_count' },
        { title: '修订', render: (_, row) => <Tag>r{row.revision}</Tag> },
        { title: '版本状态', render: (_, row) => <StatusTag value={row.revision_status}/> },
        { title: '操作', fixed: 'right', render: (_, row) => <Button type="link" onClick={() => load(row)}>查看图谱</Button> },
      ]}/></Card> : <><div className="detail-navigation"><Button icon={<ArrowLeftOutlined/>} onClick={() => { requestId.current++; setSelected(null); setData(null); setGraph(null); setError(''); }}>返回列表</Button><span>{displayName(selected)} · {selected.recipe_id}</span><Button icon={<ReloadOutlined/>} loading={loading} onClick={() => load()}>刷新图谱</Button></div>{loading && !data && <Card loading/>}</>}
    {error && <Alert className="section-gap" type="error" title={error} action={<Button onClick={() => load()}>重试</Button>}/>}
    {data && <><Card className="section-gap" title="图谱来源版本" extra={<Tag>已存储图谱资产</Tag>}><Table rowKey={s => `${s.kind}:${s.asset_id}:${s.revision}`} dataSource={data.sources} pagination={{ pageSize: 5, showSizeChanger: false }} scroll={{ x: 650 }} locale={{ emptyText: '暂无已保存的图谱资产' }} columns={[
        { title: '图谱类型', render: (_, s) => s.category === 'structured_graph' ? '旧版分层图' : '已保存语义资产' },
        { title: '资产编号', dataIndex: 'asset_id', ellipsis: true },
        { title: '修订', render: (_, s) => `r${s.revision}` },
        { title: '操作', render: (_, s) => { const index = data.sources.indexOf(s); return <Button type="link" disabled={loading} onClick={() => changeSource(index)}>{index === sourceIndex ? '当前版本' : '查看此版'}</Button>; } },
      ]}/></Card>
      <Card className="section-gap" loading={loading}><div className="process-workspace"><GraphViewer graph={graph} onSelect={setNode} selected={node} title="已保存知识图谱"/><aside className="node-panel"><h3>节点与关系详情</h3>{node ? <><h4>{node.label}</h4><JsonViewer value={node.raw}/><h4>关联关系</h4><JsonViewer value={graph.edges.filter(e => e.source === node.id || e.target === node.id)}/></> : <p className="muted">点击节点查看来源字段与关系。</p>}</aside></div></Card>
    </>}
  </>;
}
