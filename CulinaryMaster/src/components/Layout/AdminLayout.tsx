import type { ReactNode } from 'react';
import { ArrowLeft, Bot, BookOpenText, FileCode2, Utensils, Video } from 'lucide-react';
import type { AdminPageKey } from '../../types/routing';
import { Breadcrumb } from '../Breadcrumb';

interface AdminLayoutProps {
  currentPage: AdminPageKey;
  children: ReactNode;
  onNavigate: (page: AdminPageKey) => void;
  onBackToHome: () => void;
}

const adminNav = [
  { key: 'recipe-library', label: '菜谱库', icon: BookOpenText },
  { key: 'video-library', label: '视频库', icon: Video },
  { key: 'process-library', label: '工艺文件库', icon: FileCode2 },
  { key: 'device-library', label: '设备库', icon: Bot },
] satisfies Array<{ key: AdminPageKey; label: string; icon: typeof BookOpenText }>;

export function AdminLayout({ currentPage, children, onNavigate, onBackToHome }: AdminLayoutProps) {
  const currentLabel = adminNav.find(item => item.key === currentPage)?.label ?? '资源管理';
  return <div className="app-shell admin-layout admin-area-page">
    <header className="topbar">
      <div className="brand"><div className="brand-mark"><Utensils size={19} /></div><div><div className="brand-name">智能烹饪专家系统</div><div className="brand-sub">管理功能</div></div></div>
      <div className="header-context"><span className="live-dot" />管理模式</div>
      <div className="user-pill"><div className="avatar">A</div><span>管理员</span></div>
    </header>
    <aside className="sidebar" aria-label="管理功能导航">
      <button className="back-to-home-btn" onClick={onBackToHome}><ArrowLeft size={16} />返回首页</button>
      <div className="side-caption">资源管理</div>
      <nav className="system-navigation">{adminNav.map(({ key, label, icon: Icon }) => <button key={key} className={`nav-item ${currentPage === key ? 'active' : ''}`} aria-current={currentPage === key ? 'page' : undefined} onClick={() => onNavigate(key)}><Icon size={17} /><span>{label}</span>{currentPage === key && <span className="nav-active-line" />}</button>)}</nav>
      <div className="sidebar-bottom"><div className="side-caption">数据管理</div><div className="service-row"><span className="status-dot success" /><span>本地存储</span></div><div className="service-row"><span className="status-dot success" /><span>资源同步</span></div><div className="version">v1.0.0 · 管理端</div></div>
    </aside>
    <main className="main-content"><Breadcrumb items={[{ label: '首页', onClick: onBackToHome }, { label: '管理功能' }, { label: currentLabel }]} />{children}</main>
  </div>;
}
