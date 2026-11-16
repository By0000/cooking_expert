import type { ReactNode } from 'react';
import type { PageMode } from '../../types';

interface Crumb {
  label: string;
  page?: PageMode;
}

interface ShellProps {
  activePage: PageMode;
  onNavigate: (page: PageMode) => void;
  crumbs: Crumb[];
  children: ReactNode;
  username?: string;
  onLogout?: () => void;
}

function NavIcon({ d }: { d: string }) {
  return (
    <svg className="ds-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" dangerouslySetInnerHTML={{ __html: d }} />
  );
}

const MAIN_NAV: { key: PageMode; label: string; icon: string; badge?: string }[] = [
  { key: 'dashboard', label: '仪表盘', icon: '<rect x="3" y="3" width="7" height="9"/><rect x="14" y="3" width="7" height="5"/><rect x="14" y="12" width="7" height="9"/><rect x="3" y="16" width="7" height="5"/>' },
  { key: 'workbench', label: '菜谱精细化', icon: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="9" y1="13" x2="15" y2="13"/><line x1="9" y1="17" x2="15" y2="17"/>', badge: '128' },
  { key: 'dag', label: 'DAG 工艺图谱', icon: '<circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><line x1="8" y1="8" x2="11" y2="15"/><line x1="16" y1="8" x2="13" y2="15"/>' },
  { key: 'lab', label: '指令生成实验室', icon: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>' },
  { key: 'pipeline', label: '全流程监控', icon: '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>' },
  { key: 'logs', label: '对话日志', icon: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>' },
];

const SYS_NAV: { key: PageMode; label: string; icon: string }[] = [
  { key: 'settings', label: '设置', icon: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>' },
  { key: 'help', label: '帮助中心', icon: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/>' },
];

export default function Shell({ activePage, onNavigate, crumbs, children, username, onLogout }: ShellProps) {
  return (
    <div className="ds-app">
      <aside className="ds-sidebar">
        <button className="ds-logo" onClick={() => onNavigate('dashboard')}>
          <div className="ds-logo-mark">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M6 13a4 4 0 0 1 12 0v5H6z"/><path d="M9 9a3 3 0 0 1 6 0"/>
            </svg>
          </div>
          <div>
            <div className="ds-logo-name">烹饪工艺</div>
            <div className="ds-logo-sub">CULINARY · OS</div>
          </div>
        </button>

        <div className="ds-nav-section">
          <div className="ds-nav-label">主导航</div>
          {MAIN_NAV.map(item => (
            <button
              key={item.key}
              className={`ds-nav-item${activePage === item.key ? ' active' : ''}`}
              onClick={() => onNavigate(item.key)}
            >
              <NavIcon d={item.icon} />
              <span>{item.label}</span>
              {item.badge && <span className="ds-badge">{item.badge}</span>}
            </button>
          ))}
        </div>

        <div className="ds-nav-section">
          <div className="ds-nav-label">系统</div>
          {SYS_NAV.map(item => (
            <button
              key={item.key}
              className={`ds-nav-item${activePage === item.key ? ' active' : ''}`}
              onClick={() => onNavigate(item.key)}
            >
              <NavIcon d={item.icon} />
              <span>{item.label}</span>
            </button>
          ))}
        </div>

        <div className="ds-system-status">
          <div className="ds-status-title"><span className="ds-status-dot"></span>系统状态 · 运行中</div>
          <div className="ds-stat-row"><span>CPU</span><span className="ds-stat-val">32%</span></div>
          <div className="ds-mini-bar"><span style={{ width: '32%' }}></span></div>
          <div className="ds-stat-row"><span>内存</span><span className="ds-stat-val">46%</span></div>
          <div className="ds-mini-bar"><span style={{ width: '46%', background: 'linear-gradient(90deg,#10b981,#34d399)' }}></span></div>
          <div className="ds-stat-row"><span>存储</span><span className="ds-stat-val">62%</span></div>
          <div className="ds-mini-bar"><span style={{ width: '62%', background: 'linear-gradient(90deg,#f97316,#fb923c)' }}></span></div>
          <div className="ds-version">v2.1.0 · build 20260501</div>
        </div>
      </aside>

      <main className="ds-main">
        <div className="ds-topbar">
          <div className="ds-crumbs">
            <button className="ds-home" onClick={() => onNavigate('dashboard')}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>
              </svg>
            </button>
            <span className="ds-crumb-sep">/</span>
            {crumbs.map((c, i) => (
              <span key={i} style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                {i > 0 && <span className="ds-crumb-sep">/</span>}
                {c.page && i < crumbs.length - 1 ? (
                  <button className="ds-crumb-link" onClick={() => c.page && onNavigate(c.page)}>{c.label}</button>
                ) : (
                  <span className={i === crumbs.length - 1 ? 'ds-crumb-active' : ''}>{c.label}</span>
                )}
              </span>
            ))}
          </div>

          <div className="ds-search">
            <svg className="ds-search-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
            <input placeholder="搜索菜谱、工艺、任务 ID 或代码片段…" />
            <span className="ds-search-kbd">⌘ K</span>
          </div>

          <div className="ds-topbar-right">
            <span className="ds-pill"><span className="ds-live-dot"></span>在线 · API 正常</span>
            <button className="ds-icon-btn">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>
              </svg>
              <span className="ds-dot"></span>
            </button>
            <div className="ds-user-chip" style={{ position: 'relative' }} onClick={onLogout} title="点击退出登录">
              <div className="ds-avatar">{username ? username.slice(0, 2).toUpperCase() : '主厨'}</div>
              <div className="ds-user-meta">
                <div className="ds-user-name">{username || '张主厨'}</div>
                <div className="ds-user-role">系统管理员</div>
              </div>
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" strokeWidth="2" title="退出登录">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>
              </svg>
            </div>
          </div>
        </div>

        <div className="ds-content">
          {children}
        </div>
      </main>
    </div>
  );
}
