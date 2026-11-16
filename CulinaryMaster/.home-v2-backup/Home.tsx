import { useEffect, useState } from 'react';
import { AlertTriangle, Bot, BookOpenText, CircleCheck, FileCog, LoaderCircle, PlayCircle, Power, Sparkles, Video } from 'lucide-react';
import { loadRecipes } from '../services/recipeStore';
import { loadVideos } from '../services/videoStore';
import { loadDevices } from '../services/deviceStore';
import { loadProcesses } from '../services/processStore';
import { taskStatusLabels } from '../services/executionTaskStore';
import { useExecutionTasks } from '../services/useExecutionTasks';
import { simulationRefreshEvent } from '../services/simulation/simulationEventBus';
import { getLocalServices, startLocalServices, type LocalServiceStatus } from '../services/localServices';

export function Home() {
  const tasks = useExecutionTasks();
  const [refreshKey, setRefreshKey] = useState(0);
  const [servicePhase, setServicePhase] = useState<'idle' | 'checking' | 'starting' | 'ready' | 'error'>('checking');
  const [serviceMessage, setServiceMessage] = useState('');
  const [serviceStatuses, setServiceStatuses] = useState<LocalServiceStatus[]>([]);
  const recipes = loadRecipes();
  const videos = loadVideos();
  const devices = loadDevices();
  useEffect(() => { const refresh = () => setRefreshKey(value => value + 1); window.addEventListener(simulationRefreshEvent, refresh); return () => window.removeEventListener(simulationRefreshEvent, refresh); }, []);
  useEffect(() => {
    let active = true;
    getLocalServices().then(result => {
      if (!active) return;
      setServiceStatuses(result.services);
      setServicePhase(result.services.filter(service => service.id !== 'neo4j').every(service => service.running) ? 'ready' : 'idle');
    }).catch(() => {
      if (active) setServicePhase('idle');
    });
    return () => { active = false; };
  }, []);
  const handleStartServices = async () => {
    setServicePhase('starting');
    setServiceMessage('正在启动本机 Python 服务，首次启动可能需要几秒…');
    try {
      const result = await startLocalServices();
      setServiceStatuses(result.services);
      setServicePhase(result.ok ? 'ready' : 'error');
      setServiceMessage(result.message ?? (result.ok ? '所需后端服务已启动。' : '服务启动失败，请检查 Python 环境。'));
    } catch (error) {
      setServicePhase('error');
      setServiceMessage(error instanceof Error ? error.message : '本地服务启动失败');
    }
  };
  void refreshKey;
  const backendStatuses = serviceStatuses.filter(service => service.id !== 'neo4j');
  const runningBackends = backendStatuses.filter(service => service.running).length;
  const neo4jStatus = serviceStatuses.find(service => service.id === 'neo4j');
  const serviceSummary = servicePhase === 'starting' ? '正在启动' : runningBackends === backendStatuses.length && runningBackends > 0
    ? neo4jStatus?.running ? '后端与图数据库已就绪' : '后端已启动，图数据库未就绪'
    : runningBackends ? `${runningBackends}/${backendStatuses.length} 个后端在线` : '后端未启动';
  const resources = [
    { label: '菜谱数量', value: recipes.length, detail: '当前菜谱库', icon: BookOpenText },
    { label: '视频数量', value: videos.length, detail: '已登记视频记录', icon: Video },
    { label: '精细化菜谱', value: recipes.filter(item => item.refinedSteps.length).length, detail: '具备精细化步骤', icon: Sparkles },
    { label: '工艺文件', value: loadProcesses().length, detail: '当前工艺文件库', icon: FileCog },
    { label: '设备数量', value: devices.length, detail: '已登记设备', icon: Bot },
    { label: '任务数量', value: tasks.length, detail: '执行任务记录', icon: PlayCircle },
  ];
  const recentTasks = [...tasks].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt)).slice(0, 5);
  return <div className="home-page">
    <section className="home-hero">
      <div className="home-hero-copy">
        <div className="home-eyebrow"><span className="home-eyebrow-dot" /> COOKING EXPERT / WORKSPACE</div>
        <h1>智能烹饪专家系统</h1>
        <p>从菜谱与视频输入，到工艺生成与设备执行。</p>
        <div className="home-hero-tags"><span><CircleCheck size={14} /> 本地资源管理</span><span><Bot size={14} /> 全流程协同</span></div>
        <button className="home-start" type="button" onClick={handleStartServices} disabled={servicePhase === 'starting'}>
          {servicePhase === 'starting' ? <LoaderCircle size={15} className="spin" /> : <Power size={15} />}
          {servicePhase === 'starting' ? '正在启动服务…' : '一键启动本地服务'}
        </button>
        {serviceMessage && <p className={`home-service-message ${servicePhase}`}>{servicePhase === 'ready' ? <CircleCheck size={13} /> : <AlertTriangle size={13} />} {serviceMessage}</p>}
        {!!serviceStatuses.length && <div className="home-service-status" role="status">{serviceStatuses.map(service => <div key={service.id}>
          <i className={service.running ? 'running' : ''} />
          <span>{service.name} · {service.port}</span>
          <strong>{service.running ? '已启动' : '未启动'}</strong>
          {service.warning && <small>{service.warning}</small>}
        </div>)}</div>}
      </div>
      <div className="home-status-panel">
        <div className="home-status-heading"><span>当前工作台</span><b className={servicePhase === 'ready' ? 'ready' : ''}>{serviceSummary}</b></div>
        <div className="home-status-grid">
          <div><span>Python 后端</span><strong>{serviceSummary}</strong></div>
          <div><span>智能处理</span><strong>本地样本</strong></div>
          <div><span>执行中的任务</span><strong>{tasks.filter(item => item.status === 'running').length} 个</strong></div>
          <div><span>在线设备</span><strong>{devices.filter(item => item.status === 'online').length} 台</strong></div>
        </div>
        <p className="home-environment-note">Python 服务用于菜谱细化与工艺图谱，数据保存在当前浏览器。</p>
      </div>
    </section>
    <div className="home-overview-grid">
      <section className="home-section resource-section"><div className="home-section-heading"><div><span className="home-section-kicker">RESOURCES</span><h2>系统资源</h2></div><p>统计来自当前浏览器资源库</p></div><div className="resource-grid">{resources.map(({ label, value, detail, icon: Icon }) => <div className="resource-card" key={label}><div className="resource-card-top"><span>{label}</span><Icon size={18} /></div><strong>{value}</strong><small>{detail}</small></div>)}</div></section>
      <section className="home-section home-recent-executions" aria-labelledby="recent-executions-heading">
        <div className="home-section-heading"><div><span className="home-section-kicker">EXECUTION LOG</span><h2 id="recent-executions-heading">最近执行动态</h2></div></div>
        <div className="home-execution-table-wrap"><table className="home-execution-table"><thead><tr><th>任务 / 设备</th><th>进度</th><th>状态</th></tr></thead><tbody>
          {recentTasks.map(task => <tr key={task.id}><td><strong>{task.recipeName}</strong><small>{task.deviceName} · {new Date(task.updatedAt).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })}</small></td><td>{task.completedSteps}/{task.steps.length}</td><td><span className={`home-task-status ${task.status}`}>{taskStatusLabels[task.status]}</span></td></tr>)}
          {!recentTasks.length && <tr><td colSpan={3} className="home-execution-empty">暂无执行记录</td></tr>}
        </tbody></table></div>
      </section>
    </div>
  </div>;
}
