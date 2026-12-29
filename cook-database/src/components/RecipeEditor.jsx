import React, { useState } from 'react';
import { Alert, Button, Input, Modal, Select, Space, Upload } from 'antd';
import { UploadOutlined } from '@ant-design/icons';
import { createRecipe } from '../api/recipes.js';
import { inputPayload } from '../utils/data.js';
import useJob from '../hooks/useJob.js';

export default function RecipeEditor({ open, onClose, onSaved }) {
  const [text, setText] = useState(''), [type, setType] = useState('text'), [name, setName] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const jobs = useJob(result => { if (['MISS', 'HIT', 'ok'].includes(result?.status)) { onSaved?.(); setText(''); onClose(); } else setError(result?.status === 'pending_review' ? '内容需要人工审核，尚未生效。请使用现有审核流程；草稿已保留。' : result?.message || '未成功保存，草稿已保留。'); });
  const active = busy || ['queued', 'running'].includes(jobs.task?.status);
  async function save() {
    try { const raw = inputPayload(text, type); setBusy(true); setError(''); const result = await createRecipe({ raw_content: raw, input_type: type, source_name: name }); jobs.start(result); }
    catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  return <Modal title="新增原始菜谱" width={780} open={open} onCancel={() => { if (!active) onClose(); }} footer={<Space><Button disabled={active} onClick={onClose}>关闭并保留草稿</Button><Button type="primary" loading={active} onClick={save} disabled={jobs.task?.status === 'disconnected'}>提交菜谱</Button></Space>}>
    <p className="muted">手动输入或导入文件，经现有菜谱服务校验后保存。单份内容限 UTF-8 2 MiB。</p>
    <Space wrap><Select aria-label="导入格式" value={type} onChange={setType} options={[{ value: 'text', label: 'TXT 文本' }, { value: 'markdown', label: 'Markdown' }, { value: 'structured_json', label: '结构化 JSON' }]}/><Upload accept=".txt,.md,.markdown,.json" showUploadList={false} beforeUpload={async file => { if (file.size > 2097152) { setError('文件超过 2 MiB，草稿未被替换。'); return false; } setText(await file.text()); setName(file.name); setType(/\.json$/i.test(file.name) ? 'structured_json' : /\.(md|markdown)$/i.test(file.name) ? 'markdown' : 'text'); setError(''); return false; }}><Button icon={<UploadOutlined/>}>导入文件</Button></Upload></Space>
    <label className="field-label">来源文件名 / 手动录入名称</label><Input value={name} onChange={e => setName(e.target.value)} placeholder="例如：番茄炒蛋.txt"/>
    <label className="field-label">菜谱原文</label><Input.TextArea aria-label="新增菜谱原文" rows={13} value={text} onChange={e => setText(e.target.value)} placeholder="填写菜名、食材及步骤，或粘贴结构化 JSON" disabled={active}/>
    {(error || jobs.error) && <Alert className="section-gap" type="error" title={error || jobs.error} showIcon/>}
    {jobs.task && <Alert className="section-gap" type="info" title={`任务 ${jobs.task.id} · ${jobs.task.status}`} description="仅任务成功且菜谱已持久化后刷新列表。" action={jobs.task.status === 'disconnected' && <Button onClick={jobs.retry}>重查任务</Button>}/>}
  </Modal>;
}
