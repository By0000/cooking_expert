import React, { useEffect, useState } from 'react';
import { api, postBody } from './api.js';
import { Badge, Card, Empty } from './components.jsx';
import { chinese, label } from './presentation.js';

export function ReviewQueue({ reviewId = '', onCompleted, initialReviews = [] }) {
  const [status, setStatus] = useState('pending_review'), [rows, setRows] = useState(initialReviews), [selected, setSelected] = useState(reviewId);
  const [detail, setDetail] = useState(null), [text, setText] = useState('{}'), [note, setNote] = useState(''), [history, setHistory] = useState([]);
  const [error, setError] = useState(''), [busy, setBusy] = useState(false), [refresh, setRefresh] = useState(0), [message, setMessage] = useState('');
  useEffect(() => { if (reviewId) setSelected(reviewId); }, [reviewId]);
  useEffect(() => {
    const abort = new AbortController();
    api('/api/reviews?' + new URLSearchParams({ status }), { signal: abort.signal }).then(data => setRows(data.reviews)).catch(e => { if (e.name !== 'AbortError') setError(e.message); });
    return () => abort.abort();
  }, [status, refresh]);
  useEffect(() => {
    if (!selected) return;
    const abort = new AbortController(); setDetail(null); setError('');
    Promise.all([api(`/api/reviews/${selected}`, { signal: abort.signal }), api(`/api/reviews/${selected}/history?include_snapshot=true`, { signal: abort.signal })]).then(([review, events]) => {
      setDetail(review); setText(JSON.stringify(review.structured, null, 2)); setNote(review.resolution.note); setHistory(events.events);
    }).catch(e => { if (e.name !== 'AbortError') setError(e.message); });
    return () => abort.abort();
  }, [selected, refresh]);
  async function action(name) {
    setError(''); setMessage(''); let structured;
    if (name === 'save' || name === 'approve') {
      try { structured = JSON.parse(text); if (!structured || Array.isArray(structured) || typeof structured !== 'object') throw new Error(); }
      catch { setError('审核内容语法不正确，必须是结构化对象。未提交任何修改。'); return; }
    }
    if (name === 'reject' && !window.confirm('拒绝后不生成资产，仍保留审核历史。确认拒绝？')) return;
    setBusy(true);
    try {
      let result = await api(`/api/reviews/${selected}/${name}`, postBody({ ...(structured ? { structured } : {}), note }));
      if (name === 'approve') result = await api(`/api/reviews/${selected}/resume`, postBody({}));
      if (result.status === 'ok' || result.status === 'completed') { onCompleted(result.recipe_id); return; }
      setMessage(result.status === 'pending_review' && name !== 'save' ? '重新校验仍有问题，任务已回到待审核，请继续修改。' : '审核操作已保存。');
    } catch (e) { setError(e.message); }
    finally { setBusy(false); setRefresh(x => x + 1); }
  }
  const editable = detail?.status === 'pending_review';
  return <div className="review-layout"><Card title="人工审核队列" description="批准后重新校验并保存标准菜谱与工艺，异常可以重试。"><label>审核状态<select value={status} onChange={e => setStatus(e.target.value)}>{['pending_review', 'resolved', 'resume_failed', 'completed', 'rejected', 'all'].map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label><button className="button secondary small" onClick={() => setRefresh(x => x + 1)}>刷新队列</button>{rows.length ? <div className="review-list">{rows.map(row => <button key={row.review_id} className={`review-card ${selected === row.review_id ? 'selected' : ''}`} onClick={() => setSelected(row.review_id)}><strong>{chinese(row.name, '待审核菜谱')}</strong><Badge value={row.status}/><small>{row.issue_count} 项校验记录</small></button>)}</div> : <Empty title="当前没有匹配任务" text="编译未通过校验的菜谱会自动保存到这里。"/>}</Card>
    <Card title="审核详情">{error && <p role="alert" className="notice danger">{chinese(error, '审核操作异常，可刷新确认状态后重试。')}</p>}{message && <p role="status" className="notice info">{message}</p>}{detail ? <><div className="result-strip"><strong>{chinese(detail.name)}</strong><Badge value={detail.status}/></div>{detail.last_error && <p className="notice warning">{chinese(detail.last_error, '上次恢复未成功，可重试。')}</p>}<ul className="warning-list">{detail.issues.map((issue, i) => <li key={i}>{chinese(issue.message, '结构或依赖需要人工检查。')}</li>)}</ul><label>结构化审核内容<textarea className="review-json" spellCheck="false" readOnly={!editable || busy} value={text} onChange={e => setText(e.target.value)}/></label><button className="button secondary small" disabled={!editable || busy} onClick={() => { try { setText(JSON.stringify(JSON.parse(text), null, 2)); } catch { setError('内容语法不正确，无法格式化。'); } }}>格式化内容</button><label>审核说明<textarea value={note} disabled={busy || !['pending_review', 'resume_failed'].includes(detail.status)} onChange={e => setNote(e.target.value)}/></label><div className="form-actions"><button className="button secondary" disabled={busy || !editable} onClick={() => action('save')}>保存修改</button><button className="button primary" disabled={busy || !editable} onClick={() => action('approve')}>{busy ? '处理中…' : '批准并继续'}</button><button className="button secondary" disabled={busy || !['pending_review', 'resume_failed'].includes(detail.status)} onClick={() => action('reject')}>拒绝</button>{['resolved', 'resume_failed'].includes(detail.status) && <button className="button primary" disabled={busy} onClick={() => action('resume')}>恢复或重试</button>}{detail.status === 'completed' && <button className="button primary" onClick={() => onCompleted(detail.recipe_id)}>查看已保存菜谱</button>}</div><details className="section-space"><summary>审核历史记录 · {history.length} 条</summary><ol className="history-list">{history.map(event => <li key={event.event_id}><strong>{label(event.action)}</strong><time>{new Date(event.at).toLocaleString('zh-CN')}</time><p>{chinese(event.note, '无附加说明')}</p>{event.snapshot && <details><summary>当时结构化快照</summary><pre className="raw-text">{JSON.stringify(event.snapshot, null, 2)}</pre></details>}</li>)}</ol></details></> : <Empty title="请选择审核任务" text="选择左侧任务，查看问题和结构化内容。"/>}</Card></div>;
}
