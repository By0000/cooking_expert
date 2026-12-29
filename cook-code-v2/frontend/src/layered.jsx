import React, { useEffect, useState } from 'react';
import { api } from './api.js';
import { Button, Empty } from './components.jsx';
import { GraphViewer, LayerGraph } from './graph.jsx';
import { downloadDocument } from './process.jsx';
import { requestError } from './presentation.js';

export function HistoricalTolerances({ tolerances = [], warnings = [] }) {
  if (!tolerances.length) return null;
  const names = { phase_definition: '阶段定义差异', state_category: '状态类别差异', depends_on_self: '历史自环', output_state: '空输出状态名称' };
  return <div className="notice info"><p>{warnings[0] || `历史数据按原样展示：${tolerances.map(item => `${names[item.code] || '历史差异'} ${item.count} 处`).join('、')}（不影响分层图显示）`}</p><details><summary>查看历史兼容说明</summary>{tolerances.map(item => <section key={item.code}><strong>{names[item.code] || '历史差异'} · {item.count} 处</strong><ul>{(item.examples || []).slice(0, 3).map((example, i) => <li key={i}><code className="literal-data">{example}</code></li>)}</ul></section>)}</details></div>;
}

export function LayeredRecipeGraph({ recipeId, initial, Viewer }) {
  const [source, setSource] = useState('layered'), [layered, setLayered] = useState(null), [data, setData] = useState(null);
  const [error, setError] = useState(''), [issues, setIssues] = useState([]), [loading, setLoading] = useState(true);
  const [legacy, setLegacy] = useState(false);
  useEffect(() => {
    if(initial && source==='layered'){ setLayered(initial); setLegacy(initial.source==='legacy'); setLoading(false); setError(''); return }
    const controller = new AbortController(); setLoading(true); setError(''); setIssues([]); setData(null);
    const suffix = source === 'semantic' ? '/graph' : source === 'raw' ? '/graph.json' : '/graph/layered';
    api(`/api/recipes/${encodeURIComponent(recipeId)}${suffix}`, { signal: controller.signal }).then(value => {
      if (source === 'layered') { setLayered(value); setLegacy(value.source === 'legacy'); } else setData(value);
    }).catch(e => { if (e.name !== 'AbortError') { setError(requestError(e)); setIssues(e.detail?.errors || []); if (e.detail?.code === 'legacy_graph_invalid') setLegacy(true); } }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [recipeId, source, initial]);
  async function downloadJSON() {
    try { const value = await api(`/api/recipes/${encodeURIComponent(recipeId)}/graph.json`); downloadDocument(value, recipeId + '_graph'); }
    catch (e) { setError(requestError(e)); setIssues(e.detail?.errors || []); }
  }
  return <section className="layered-recipe-graph"><div className="graph-source-selector"><label>图谱来源<select value={source} onChange={event => setSource(event.target.value)}><option value="layered">旧版分层图</option>{legacy && <option value="raw">历史原图（原始 JSON）</option>}<option value="semantic">语义关系图（非旧版）</option></select></label><Button variant="secondary small" icon="download" onClick={downloadJSON}>下载图谱 JSON</Button></div>{loading ? <p role="status">正在读取旧版图谱…</p> : error ? <div className="notice danger" role="alert"><p>{error}</p>{issues.length > 0 && <details><summary>查看具体校验问题（{issues.length} 项）</summary><ul>{issues.map((issue, i) => <li key={i} className="literal-data">{issue}</li>)}</ul></details>}<p>不会补造节点或改用语义投影冒充分层图。</p></div> : source === 'semantic' ? <><p className="notice info">当前版本语义关系图，非旧版分层图。</p><LayerGraph data={data}/></> : source === 'raw' ? <><p className="muted">仅显示唯一权威历史原图，不列重复副本。</p><pre className="raw-text literal-data">{JSON.stringify(data, null, 2)}</pre></> : layered?.svg ? <><p className="muted">{layered.source === 'legacy' ? '权威历史图谱' : '编译菜谱图谱'} · 自上而下五层结构</p><HistoricalTolerances tolerances={layered.tolerances} warnings={layered.warnings}/>{Viewer?<Viewer svg={layered.svg} dishId={recipeId} dishName={layered.name}/>:<GraphViewer svg={layered.svg} title={layered.name + '-graph'} downloadName={recipeId + '_graph.svg'}/>}</> : <Empty title="没有可显示的分层图" text="请检查菜谱图谱来源与校验信息。"/>}</section>;
}
