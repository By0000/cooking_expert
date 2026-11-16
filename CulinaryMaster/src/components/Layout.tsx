import { ReactNode } from 'react';
import { Activity, BookOpenText, Bot, Video, CircleHelp, FileCode2, FileSearch, House, PlayCircle, Send, Utensils } from 'lucide-react';
import type { PageKey } from '../types/cooking';
import { WorkflowNav } from './WorkflowNav';

const nav: { key: PageKey; label: string; icon: any; index: string }[] = [
  { key: 'home', label: '首页', icon: House, index: '00' },
  { key: 'recipes', label: '菜谱库', icon: BookOpenText, index: '01' },
  { key: 'videos', label: '视频库', icon: Video, index: '02' },
  { key: 'devices', label: '设备库', icon: Bot, index: '03' },
  { key: 'processFiles', label: '工艺文件库', icon: FileCode2, index: '04' },
  { key: 'replication', label: '烹饪大师复刻', icon: PlayCircle, index: '05' },
  { key: 'execution', label: '执行中心', icon: Send, index: '06' },
  { key: 'qa', label: '烹饪问答', icon: CircleHelp, index: '07' },
];

export function Layout({ page, setPage, children, caseName }: { page: PageKey; setPage: (p: PageKey) => void; children: ReactNode; caseName: string }) {
  return <div className="app-shell">
    <header className="topbar">
      <div className="brand"><div className="brand-mark"><Utensils size={19} /></div><div><div className="brand-name">智能烹饪专家系统</div><div className="brand-sub">AI COOKING EXPERT PLATFORM</div></div></div>
      <div className="header-context"><span className="live-dot" />工作环境 <span className="header-divider" /> <span className="muted">当前样本</span><strong>{caseName}</strong></div>
      <div className="user-pill"><div className="avatar">E</div><span>本地环境 · 未连接设备</span></div>
    </header>
    <aside className="sidebar" aria-label="系统导航">
      <div className="side-caption">烹饪工作台</div>
      <nav className="system-navigation">{nav.map(({ key, label, icon: Icon, index }) => <button key={key} className={`nav-item ${page === key ? 'active' : ''}`} aria-current={page === key ? 'page' : undefined} onClick={() => setPage(key)}><span className="nav-index">{index}</span><Icon size={17} /><span>{label}</span>{page === key && <span className="nav-active-line" />}</button>)}</nav>
      <div className="sidebar-bottom"><div className="side-caption">环境说明</div><ServiceStatus label="资源管理" status="本地保存" /><ServiceStatus label="菜谱复刻" status="样本处理" /><ServiceStatus label="执行中心" status="任务管理" /><div className="version">v1.0.0 · 工作环境</div></div>
    </aside>
    <main className="main-content">{page !== 'home' && <WorkflowNav page={page} go={setPage} />}{children}</main>
  </div>;
}

function ServiceStatus({ label, status }: { label: string; status: string }) { return <div className="service-row"><span className="status-dot success" /><span>{label}</span><span className="service-ok">{status}</span></div>; }

export const IconFor = { FileSearch, Bot, CircleHelp, Activity };
