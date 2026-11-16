import { AlertTriangle, CheckCircle2, CircleCheck, LoaderCircle, Power } from 'lucide-react';
import type { useHomeData } from '../../pages/Home/useHomeData';
import { TaskLogCard } from './TaskLogCard';

type HomeData = ReturnType<typeof useHomeData>;

export function HeroSection({ data }: { data: HomeData }) {
  const { servicePhase, serviceMessage, serviceStatuses, handleStartServices, recentTasks, tasks } = data;
  return <section className="home-hero home-hero-v2" aria-label="系统状态与执行任务">
    <div className="home-hero-copy home-reveal">
      <div className="home-eyebrow"><span className="home-eyebrow-dot" /> CULINARY MASTER / WORKSPACE</div>
      <h1>把好味道，<em>变成可执行的流程。</em></h1>
      <p>从菜谱与视频输入，到工艺生成与设备执行。</p>
      <button className="home-start" type="button" onClick={handleStartServices} disabled={servicePhase === 'starting'}>
        {servicePhase === 'starting' ? <LoaderCircle size={16} className="spin" /> : <Power size={16} />}
        {servicePhase === 'starting' ? '正在启动服务…' : '一键启动服务'}
      </button>
      {serviceMessage && <p className={`home-service-message ${servicePhase}`} role="status">{servicePhase === 'ready' ? <CircleCheck size={14} /> : <AlertTriangle size={14} />} {serviceMessage}</p>}
      <div className={`home-ready-pill ${servicePhase === 'ready' ? 'ready' : servicePhase === 'starting' ? 'starting' : 'idle'}`}><i /><span>烹饪专家系统已就绪</span></div>
      <details className="home-service-details">
        <summary>查看服务明细</summary>
        {!!serviceStatuses.length ? <div className="home-service-status">{serviceStatuses.map(service => <div key={service.id}>
          <i className={service.running ? 'running' : ''} /><span>{service.name} · {service.port}</span><strong>{service.running ? '已启动' : '未启动'}</strong>
          {service.warning && <small>{service.warning}</small>}
        </div>)}</div> : <p>尚未获取服务状态；启动后可在此查看端口与诊断信息。</p>}
      </details>
    </div>
    <div className="home-hero-log home-visual-in"><TaskLogCard tasks={recentTasks} totalCount={tasks.length} /></div>
  </section>;
}
