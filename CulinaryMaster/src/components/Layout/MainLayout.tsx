import type { ReactNode } from 'react';
import { Utensils } from 'lucide-react';

interface MainLayoutProps {
  children: ReactNode;
}

export function MainLayout({ children }: MainLayoutProps) {
  return <div className="app-shell">
    <header className="topbar">
      <div className="brand">
        <div className="brand-mark"><Utensils size={19} /></div>
        <div><div className="brand-name">智能烹饪专家系统</div><div className="brand-sub">AI COOKING EXPERT PLATFORM</div></div>
      </div>
      <div className="header-context"><span className="live-dot" />工作环境</div>
      <div className="user-pill"><div className="avatar">E</div><span>本地环境 · 未连接设备</span></div>
    </header>
    <main className="main-content main-content-full">{children}</main>
  </div>;
}
