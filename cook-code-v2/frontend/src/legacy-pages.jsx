import React, { useEffect, useRef, useState } from 'react';
import { Badge, Button, Card, Empty, Icon, Modal } from './components.jsx';
import { api } from './api.js';
import { catalogRecipes } from './catalog.js';
import { label, recipeName, requestError } from './presentation.js';
import { StepLayers, DeviceProcessViewer, downloadDocument } from './process.jsx';

export function LegacyHome({ recipes, devices, health, config, recentTasks, go, refresh }) {
  const resources = [{ label: '菜谱资源', value: recipes.length, detail: '已确定的历史菜谱', icon: 'book', page: 'recipes' }, { label: '标准工艺', value: recipes.filter(row => row.layers?.process).length, detail: '已保存标准工艺的菜谱', icon: 'process', page: 'files' }, { label: '设备资源', value: Object.keys(devices?.devices || {}).length, detail: '真实适配能力，未连接设备', icon: 'device', page: 'devices' }];
  return <div className="home-entry-page home-v2"><section className="home-hero home-hero-v2"><div className="home-hero-copy"><div className="home-eyebrow"><span className="home-eyebrow-dot"/>烹饪大师 / 工作台</div><h1>把好味道，<em>变成可执行的流程。</em></h1><p>从菜谱与视频输入，到工艺生成与设备执行。</p><button className="home-start" onClick={refresh}><Icon name="refresh" size={16}/>检查服务状态</button><div className={`home-ready-pill ${health ? 'ready' : 'idle'}`}><i/><span>{health ? '烹饪专家系统已就绪' : '等待连接本地服务'}</span></div><details className="home-service-details"><summary>查看服务明细</summary><div className="home-service-status">{[['本地服务', health ? '已连接' : '未连接'], ['模型配置', config?.llm?.llm_configured ? '已填写，未验证连接' : '未配置'], ['知识图谱', '本地投影可查询'], ['真实设备', '未连接、未下发']].map(([name, value]) => <div key={name}><i className={health && name === '本地服务' ? 'running' : ''}/><span>{name}</span><strong>{value}</strong></div>)}</div></details></div><div className="home-hero-log"><article className="home-task-log"><header><div><span className="home-task-log-kicker">本次会话</span><h2>最近任务</h2></div><span className="home-task-log-count">{recentTasks.length} 条</span></header>{recentTasks.length ? recentTasks.map(task => <div className="home-task-log-row" key={task.id}><div className="home-task-log-main"><span className="home-task-log-icon"><Icon name="process"/></span><strong>{recipeName(task.result)}</strong><Badge value={task.result?.status}/></div></div>) : <div className="home-task-log-empty"><Icon name="process" size={26}/><strong>暂无任务记录</strong><p>这里只显示本次会话实际收到的结果</p></div>}<footer className="workspace-note">设备执行任务尚未接入，不展示模拟进度。</footer></article></div></section><section className="home-section"><div className="home-section-heading"><div><span className="home-section-kicker">工作区域</span><h2>选择工作区域</h2></div><p>用户操作与系统资源管理分区协作</p></div><div className="home-number-grid">{[{ number: '01', title: '用户功能', text: '使用烹饪工作流：视频转菜谱、流程图、工艺生成、智能问答与执行。', cta: '进入用户工作区', tone: 'peach', icon: 'chef', page: 'replica' }, { number: '02', title: '管理功能', text: '维护系统资源与本地数据，管理菜谱、视频、工艺文件和设备。', cta: '进入资源管理', tone: 'sage', icon: 'settings', page: 'recipes' }].map(item => <button className={`home-number-card ${item.tone}`} key={item.number} onClick={() => go(item.page)}><span className="home-number-card-top"><span>{item.number}</span><Icon name={item.icon} size={22}/></span><strong>{item.title}</strong><span className="home-number-description">{item.text}</span><span className="home-number-cta">{item.cta}<Icon name="arrow" size={15}/></span></button>)}</div></section><section className="home-section"><div className="home-section-heading"><div><span className="home-section-kicker">资源概览</span><h2>工作台概览</h2></div><p>本机资源与服务状态</p></div><div className="home-resource-grid">{resources.map((item, i) => <button className="home-resource-card" key={item.label} onClick={() => go(item.page)}><div className="home-resource-top"><span>0{i + 1} / 资源</span><Icon name={item.icon}/></div><strong>{health ? item.value : '—'}</strong><span>{item.label}</span><small>{item.detail}</small></button>)}</div><div className="home-status-strip"><span>本地服务：{health ? '已连接' : '未连接'}</span><span>设备指令未下发</span><span>数据来自当前资产存储</span></div></section></div>;
}

export function InterfacePlaceholder({ kind, go }) {
  const title = kind === 'agent' ? '智能问答' : '烹饪大师复刻';
  return <div className="replica-workspace placeholder-workspace"><Card title={title} description={kind === 'agent' ? '保留问答 接口接入位置，本轮不启用问答逻辑。' : '保留视频转菜谱 接口接入位置，本轮不进行视频识别、分析或生成。'}><div className="replica-video-empty"><Icon name={kind === 'agent' ? 'chat' : 'video'} size={42}/><strong>{title}接口待接入</strong><span>没有模拟结果或自动推进</span></div><Button variant="secondary" onClick={() => go(kind === 'agent' ? 'graph' : 'videos')}>{kind === 'agent' ? '查询真实菜谱图谱' : '打开视频库'}</Button></Card><Card title="工作流"><ol className="interface-steps">{['视频输入', '菜谱内容', '知识图谱', '标准工艺', '设备执行函数'].map(text => <li key={text}>{text}</li>)}</ol><p className="muted">视频转菜谱仅预留接入位置；已有菜谱、图谱和工艺可直接查询。</p><Button variant="secondary" onClick={() => go('recipes')}>查看真实菜谱</Button></Card></div>;
}

export function VideoLibrary({ recipes, onRecipe }) {
  const [videos, setVideos] = useState([]), [query, setQuery] = useState(''), [preview, setPreview] = useState(null), [error, setError] = useState('');
  const urls = useRef(new Set());
  useEffect(() => () => urls.current.forEach(url => URL.revokeObjectURL(url)), []);
  function upload(files) {
    const accepted = [];
    for (const file of files) {
      if (!file.type.startsWith('video/') && !/\.(mp4|webm|mov|m4v|ogv)$/i.test(file.name)) { setError('请选择视频文件'); continue; }
      const url = URL.createObjectURL(file); urls.current.add(url);
      accepted.push({ id: crypto.randomUUID(), title: file.name, url, recipeId: '', bytes: file.size });
    }
    setVideos(rows => [...accepted, ...rows]);
  }
  const filtered = videos.filter(video => `${video.title} ${recipeName(recipes.find(row => row.recipe_id === video.recipeId))}`.includes(query));
  return <><div className="video-library-toolbar"><div><strong>视频资产 <Badge>{videos.length} 条</Badge></strong><span>本地文件仅在当前会话预览，关联不会写入服务器</span></div><label className="recipe-search"><input placeholder="搜索视频或菜谱" value={query} onChange={e => setQuery(e.target.value)}/></label><label className="button primary video-upload-button"><Icon name="plus" size={16}/>上传视频<input type="file" multiple accept="video/*" onChange={e => { upload([...e.target.files]); e.target.value = ''; }}/></label></div><p className="notice info">当前 V2 尚无视频上传与绑定持久化 接口。这里使用你实际选择的文件播放，并提供会话内关联；刷新后清空。视频识别与转换未启用。</p>{error && <p role="alert" className="notice danger">{error}</p>}<div className="video-library-grid">{filtered.map(video => <Card key={video.id} className="video-library-card"><button className="video-thumb" onClick={() => setPreview(video.id)} aria-label={`播放${video.title}`}><video src={video.url} preload="metadata"/><i>▶</i></button><div className="video-library-card-body"><div className="video-library-title"><strong>{video.title}</strong><Badge>本地</Badge></div><span className="video-library-meta">{(video.bytes / 1024 / 1024).toFixed(1)} 兆字节 · 会话内文件</span><label className="video-bind"><select aria-label="关联菜谱（仅本次会话）" value={video.recipeId} onChange={e => setVideos(rows => rows.map(row => row.id === video.id ? { ...row, recipeId: e.target.value } : row))}><option value="">选择此视频对应的菜谱</option>{recipes.map(row => <option value={row.recipe_id} key={row.recipe_id}>{row.name}</option>)}</select></label>{video.recipeId && <Button variant="secondary small" onClick={() => onRecipe(video.recipeId)}>查看关联菜谱</Button>}<div className="video-card-actions"><Button variant="secondary small" onClick={() => { URL.revokeObjectURL(video.url); urls.current.delete(video.url); setVideos(rows => rows.filter(row => row.id !== video.id)); }}>移除本地预览</Button></div></div></Card>)}</div>{!filtered.length && <Empty title="暂无匹配视频" text="上传真实本地视频以预览和选择关联菜谱。"/>}{preview && <Modal title={videos.find(row => row.id === preview)?.title} onClose={() => setPreview(null)}><div className="video-preview-modal"><video controls playsInline src={videos.find(row => row.id === preview)?.url}/><small>真实文件播放；不触发分析或生成。</small></div></Modal>}</>;
}

export const isStandardProcess = v => v.kind === 'process';
export const isExecutionFile = v => v.kind === 'artifact' && v.status === 'valid' && Boolean(v.natural_keys?.device_id || v.category === 'execution');

export function ProcessLibrary(props) {
  return <FileLibrary {...props} accept={isStandardProcess} Detail={StandardDetail}/>;
}

export function ExecutionFileLibrary(props) {
  return <FileLibrary {...props} accept={isExecutionFile} Detail={ExecutionDetail} execution/>;
}

function useDeviceMatches(query) {
  const [matches, setMatches] = useState([]);
  useEffect(() => {
    let active = true;
    setMatches([]);
    if (!query.trim()) return;
    const timer = setTimeout(() => {
      api('/api/devices?q=' + encodeURIComponent(query.trim()))
        .then(data => { if (active) setMatches(Object.keys(data.devices)); })
        .catch(() => { if (active) setMatches([]); });
    }, 200);
    return () => { active = false; clearTimeout(timer); };
  }, [query]);
  return matches;
}

function FileLibrary({ recipes, devices, onRecipe, accept, Detail, execution = false }) {
  const [files, setFiles] = useState([]), [query, setQuery] = useState(''), [state, setState] = useState(''), [selected, setSelected] = useState(null), [document, setDocument] = useState(null), [error, setError] = useState(''), [loading, setLoading] = useState(false);
  useEffect(() => {
    const controller = new AbortController(); let active = true;
    setLoading(true); setError('');
    (async () => {
      const collected = [], failures = [];
      // Bound concurrent reads; never generate assets while browsing the library.
      const queue = [...recipes];
      await Promise.all(Array.from({ length: Math.min(4, queue.length) }, async () => {
        while (queue.length && !controller.signal.aborted) {
          const recipe = queue.shift();
          try { const data = await api(`/api/recipes/${encodeURIComponent(recipe.recipe_id)}/assets`, { signal: controller.signal }); collected.push(...(data.versions || []).filter(accept).map(v => ({ ...v, recipe }))); }
          catch (e) { if (e.name !== 'AbortError') failures.push(recipe.name); }
        }
      }));
      if (active) { setFiles(collected); setLoading(false); if (failures.length) setError(`${failures.length} 道菜谱的文件读取失败，请重新进入本页重试。`); }
    })();
    return () => { active = false; controller.abort(); };
  }, [recipes, accept]);
  useEffect(() => {
    setDocument(null); if (!selected) return;
    const controller = new AbortController();
    api(selected.url, { signal: controller.signal }).then(data => { if (!controller.signal.aborted) setDocument(data); }).catch(e => { if (e.name !== 'AbortError') setError(requestError(e)); });
    return () => controller.abort();
  }, [selected]);
  const title = execution ? '执行文件' : '工艺文件';
  function deviceName(row) {
    const id = row.natural_keys?.device_id;
    return execution ? devices?.devices?.[id]?.display_name || '未知设备' : '通用标准工艺';
  }
  const matches = useDeviceMatches(execution ? query : "");
  const filtered = files.filter(v => (!state || v.status === state) &&
    ((execution && matches.includes(v.natural_keys?.device_id)) || [v.recipe.name, v.asset_id, execution && deviceName(v)].some(text => text && text.toLowerCase().includes(query.trim().toLowerCase()))));
  return <>
    {error && <p className="notice danger">{error}</p>}
    {selected ? <>
      <Button variant="secondary" icon="back" onClick={() => { setSelected(null); setDocument(null); }}>返回{title}库</Button>
      <div className="process-detail-meta">
        <div><span>来源菜谱</span><strong>{selected.recipe.name}</strong></div>
        <div><span>关联设备</span><strong>{deviceName(selected)}</strong></div>
        <div><span>{execution ? '执行版本' : '工艺版本'}</span><strong>第 {selected.revision} 版</strong></div>
        <div><span>当前状态</span><Badge value={selected.status}/></div>
      </div>
      <Button variant="secondary" onClick={() => onRecipe(selected.recipe.recipe_id)}>查看来源菜谱</Button>
      {document ? <Detail selected={selected} file={document} devices={devices} device={deviceName(selected)}/>
        : !error && <p role="status">正在读取文件…</p>}
    </> : <>
      <div className="process-library-toolbar">
        <div><strong>{execution ? '执行文件列表' : '标准工艺列表'}</strong>
          <span>{execution ? '已保存的设备执行文件；不派发、不模拟' : '仅列出已保存的标准工艺文件；设备执行文件请到执行文件库查看'}</span>
        </div>
        <label className="recipe-search"><input value={query} onChange={e => setQuery(e.target.value)}
          placeholder={execution ? '搜索菜谱、设备或执行文件编号' : '搜索菜谱或标准工艺文件'}/></label>
        <select aria-label={title + '状态'} value={state} onChange={e => setState(e.target.value)}>
          <option value="">全部状态</option>
          {[...new Set(files.map(v => v.status))].map(status => <option key={status} value={status}>{label(status)}</option>)}
        </select>
      </div>
      {loading && <p role="status">正在读取{title}…</p>}
      <Card className="process-library-table-card"><div className="table-scroll"><table>
        <thead><tr><th>文件编号</th><th>菜谱</th><th>设备</th><th>版本</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>{filtered.map(v => <tr key={v.asset_id + ':' + v.revision}>
          <td><code className="literal-data">{v.asset_id}</code></td><td>{v.recipe.name}</td><td>{deviceName(v)}</td>
          <td>第 {v.revision} 版</td><td><Badge value={v.status}/></td>
          <td><Button variant="secondary small" onClick={() => setSelected(v)}>查看详情</Button></td>
        </tr>)}</tbody>
      </table></div>
      {!loading && !filtered.length && <Empty title={execution ? '暂无匹配执行文件' : '暂无匹配标准工艺'} text="仅列出现有资产记录。"/>}</Card>
    </>}
  </>;
}

function StandardDetail({ selected, file }) {
  return <>
    <div className="process-detail-actions"><Button icon="download" onClick={() => downloadDocument(file, selected.recipe.name + '工艺文件')}>下载工艺文件</Button></div>
    <Card><StepLayers data={file.payload || file}/></Card>
    <details><summary>标准工艺文件</summary><pre className="raw-text literal-data">{JSON.stringify(file, null, 2)}</pre></details>
  </>;
}

export function ExecutionDetail({ selected, file, devices, device }) {
  const body = file.payload?.payload ?? file.payload;
  const name = [selected.recipe.name, device, selected.asset_id.slice(-8)].join('-');
  const known = Array.isArray(body?.calls) || Array.isArray(body?.cooking_workflow) || Boolean(body?.device_type);
  return <Card>
    {body?.device_type !== 'openfire' && <p>标识标签：<code className="literal-data">{body?.tag || '未记录'}</code></p>}
    <p>文件类别：{known && selected.status === 'valid' ? '有效执行文件' : '其他执行文件'}</p>
    <div className="process-detail-actions">
      <Button icon="download" onClick={() => downloadDocument(body ?? file, name)}>下载执行文件</Button>
    </div>
    {known ? <DeviceProcessViewer result={{ artifact: file.payload, device_id: selected.natural_keys?.device_id, dispatched: false }} devices={devices}/> : <>
      <p className="notice info">无法识别执行文件格式，请查看原文。</p>
      <details><summary>执行文件原文</summary><pre className="raw-text literal-data">{JSON.stringify(file, null, 2)}</pre></details>
    </>}
  </Card>;
}

export function DeviceLibrary({ devices, onExecution }) {
  const [query, setQuery] = useState(''), [selected, setSelected] = useState(null);
  const matches = useDeviceMatches(query);
  const entries = Object.entries(devices?.devices || {}), filtered = entries.filter(([id, item]) => matches.includes(id) || `${id} ${item.display_name}`.includes(query));
  return <><div className="device-monitor"><div><strong>{entries.length}</strong><span>设备适配器</span></div><div><strong>未连接</strong><span>真实设备状态</span></div><div><strong>未下发</strong><span>真实设备指令</span></div></div><div className="recipe-library-toolbar"><strong>设备资源</strong><label className="recipe-search"><input placeholder="搜索设备" value={query} onChange={e => setQuery(e.target.value)}/></label></div><div className="device-library-grid">{filtered.map(([id, item]) => <Card key={id} className="device-library-card"><div className="device-library-heading"><span className="device-library-icon"><Icon name="device" size={25}/></span><div><h2>{item.display_name}</h2><span>设备适配器</span></div><Badge>未连接</Badge></div><div className="device-library-capabilities"><span>设备能力</span><div><Badge value={item.execution}/>{item.requires_recipe_validation && <Badge>逐菜谱校验</Badge>}<Badge>{item.dispatch_available ? '接口声明可派发，未验证连接' : '派发未开放'}</Badge></div></div><small className="device-library-id literal-data">{id}</small><div className="device-library-actions"><Button variant="secondary" onClick={() => setSelected(id)}>能力详情</Button><Button variant="secondary" onClick={() => onExecution(id)}>查看执行工艺</Button></div></Card>)}</div><p className="device-library-note">设备管理信息来自现有 接口；新增、编辑与删除设备接口未开放，页面不写入本地虚拟设备。</p>{selected && <Modal title={devices.devices[selected].display_name} onClose={() => setSelected(null)}><p>真实设备未连接，不会下发指令。</p><pre className="raw-text literal-data">{JSON.stringify(devices.devices[selected], null, 2)}</pre></Modal>}</>;
}
