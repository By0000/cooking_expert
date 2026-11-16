import type { ReactNode } from 'react';
import { ArrowLeft, FileCode2, GitBranch, MessageCircle, PlayCircle, Send, Utensils } from 'lucide-react';
import type { UserPageKey } from '../../types/routing';
import { Breadcrumb } from '../Breadcrumb';

interface UserLayoutProps {
  currentPage: UserPageKey;
  children: ReactNode;
  onNavigate: (page: UserPageKey) => void;
  onBackToHome: () => void;
  caseName?: string;
}

const userNav = [
  { key: 'video-to-recipe', label: '烹饪大师复刻', icon: PlayCircle },
  { key: 'recipe-to-graph', label: '流程查询', icon: GitBranch },
  { key: 'recipe-to-process', label: '工艺查询', icon: FileCode2 },
  { key: 'cooking-qa', label: '智能问答', icon: MessageCircle },
  { key: 'execution', label: '执行中心', icon: Send },
] satisfies Array<{ key: UserPageKey; label: string; icon: typeof PlayCircle }>;

export function UserLayout({ currentPage, children, onNavigate, onBackToHome, caseName }: UserLayoutProps) {
  const currentLabel = userNav.find(item => item.key === currentPage)?.label ?? '用户功能';
  return <div className="app-shell user-layout user-area-page">
    <header className="topbar">
      <div className="brand"><div className="brand-mark"><Utensils size={19} /></div><div><div className="brand-name">智能烹饪专家系统</div><div className="brand-sub">用户功能</div></div></div>
      {caseName && <div className="header-context"><span className="live-dot" />当前样本 <span className="header-divider" /><strong>{caseName}</strong></div>}
      <div className="user-pill"><div className="avatar">U</div><span>用户模式</span></div>
    </header>
    <aside className="sidebar" aria-label="用户功能导航">
      <button className="back-to-home-btn" onClick={onBackToHome}><ArrowLeft size={16} />返回首页</button>
      <div className="side-caption">用户功能</div>
      <nav className="system-navigation">{userNav.map(({ key, label, icon: Icon }) => <button key={key} className={`nav-item ${currentPage === key ? 'active' : ''}`} aria-current={currentPage === key ? 'page' : undefined} onClick={() => onNavigate(key)}><Icon size={17} /><span>{label}</span>{currentPage === key && <span className="nav-active-line" />}</button>)}</nav>
      <div className="sidebar-bottom"><div className="side-caption">功能说明</div><div className="service-row"><span className="status-dot success" /><span>视频处理</span></div><div className="service-row"><span className="status-dot success" /><span>菜谱精细化</span></div><div className="service-row"><span className="status-dot success" /><span>工艺生成</span></div><div className="version">v1.0.0 · 用户端</div></div>
    </aside>
    <main className="main-content"><Breadcrumb items={[{ label: '首页', onClick: onBackToHome }, { label: '用户功能' }, { label: currentLabel }]} />{children}</main>
  </div>;
}
