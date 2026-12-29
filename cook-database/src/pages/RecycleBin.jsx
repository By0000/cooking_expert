import React, { useEffect, useState } from 'react';
import { Alert, Button, Card, Select, Space, Table, Tag } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { allRecords } from '../api/knowledgeBase.js';
import { LAYERS, displayName } from '../utils/data.js';

export default function RecycleBin({ onOpen, refreshToken }) {
  const [layer, setLayer] = useState('all'), [rows, setRows] = useState([]), [error, setError] = useState(''), [loading, setLoading] = useState(false), [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true; setLoading(true); setError('');
    Promise.all(Object.keys(LAYERS).map(type => allRecords({ layer: type, state: 'archived' }))).then(values => { if (active) setRows(values.flatMap(v => v.items)); }).catch(e => { if (active) setError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [reload, refreshToken]);
  return <><div className="page-heading"><div><span className="eyebrow">ARCHIVE & REVISION CONTROL</span><h1>回收站与版本管理</h1><p>恢复归档记录，沿资产身份追溯修订与数据来源。</p></div><Button icon={<ReloadOutlined/>} onClick={() => setReload(n => n + 1)}>刷新</Button></div>
    <Alert type="info" showIcon title="回收站显示后端当前可查询的归档记录" description="现有列表仅返回资产当前修订的归档状态；历史归档、删除原因及时间未完整开放。缺失字段显示暂不可用。版本比较在各记录详情的修订历史中进行。"/>
    <Card className="section-gap"><Space className="section-bottom"><Select aria-label="回收站类型" value={layer} onChange={setLayer} style={{ width: 200 }} options={[{ value: 'all', label: '全部数据类型' }, ...Object.entries(LAYERS).map(([value, label]) => ({ value, label }))]}/><Tag>{rows.length} 条可查询归档</Tag></Space>{error && <Alert type="error" title={error}/>}
      <Table rowKey="key" loading={loading} dataSource={rows.filter(row => layer === 'all' || row.layer === layer)} scroll={{ x: 900 }} columns={[{ title: '记录名称', render: (_, row) => [displayName(row), row.display_name].filter(Boolean).join(' · ') }, { title: '类型', render: (_, row) => LAYERS[row.layer] }, { title: '修订', render: (_, row) => `r${row.revision}` }, { title: '删除时间', render: (_, row) => row.deleted_at || '暂不可用' }, { title: '删除原因', render: (_, row) => row.reason || '暂不可用' }, { title: '操作', render: (_, row) => <Button type="link" onClick={() => onOpen(row.layer, row.key)}>查看并恢复</Button> }]}/>
    </Card>
  </>;
}
