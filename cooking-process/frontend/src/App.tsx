import { useState } from 'react';
import { ConfigProvider } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import type { PageMode } from './types';
import Shell from './components/layout/Shell';
import AuthPage from './pages/AuthPage';
import DashboardPage from './pages/DashboardPage';
import WorkbenchPage from './pages/WorkbenchPage';
import DagBuilderPage from './pages/DagBuilderPage';
import LabPage from './pages/LabPage';
import PipelineMonitorPage from './pages/PipelineMonitorPage';
import LogsPage from './pages/LogsPage';
import SettingsPage from './pages/SettingsPage';
import HelpPage from './pages/HelpPage';
import './styles/design.css';
import './index.css';

const CRUMBS: Record<PageMode, { label: string; page?: PageMode }[]> = {
  dashboard: [{ label: '仪表盘' }],
  workbench: [{ label: '工作台', page: 'dashboard' }, { label: '01 · 菜谱精细化' }],
  dag: [{ label: '工作台', page: 'dashboard' }, { label: '02 · DAG 工艺图谱' }],
  lab: [{ label: '工作台', page: 'dashboard' }, { label: '03 · 指令生成实验室' }],
  pipeline: [{ label: '工作台', page: 'dashboard' }, { label: '04 · 全流程自动化监控' }],
  logs: [{ label: '系统' }, { label: '对话日志' }],
  settings: [{ label: '系统' }, { label: '设置' }],
  help: [{ label: '系统' }, { label: '帮助中心' }],
};

function getStoredSession(): string | null {
  try {
    const s = localStorage.getItem('culinary_session') || sessionStorage.getItem('culinary_session');
    if (!s) return null;
    const session = JSON.parse(s);
    return session.username ?? null;
  } catch {
    return null;
  }
}

export default function App() {
  const [username, setUsername] = useState<string | null>(getStoredSession);
  const [page, setPage] = useState<PageMode>('dashboard');

  function handleLogin(name: string) {
    setUsername(name);
    setPage('dashboard');
  }

  function handleLogout() {
    localStorage.removeItem('culinary_session');
    sessionStorage.removeItem('culinary_session');
    setUsername(null);
  }

  if (!username) {
    return (
      <ConfigProvider locale={zhCN} theme={{ token: { borderRadius: 8, colorPrimary: '#3b82f6' } }}>
        <AuthPage onLogin={handleLogin} />
      </ConfigProvider>
    );
  }

  return (
    <ConfigProvider locale={zhCN} theme={{ token: { borderRadius: 8, colorPrimary: '#3b82f6' } }}>
      <Shell activePage={page} onNavigate={setPage} crumbs={CRUMBS[page]} username={username} onLogout={handleLogout}>
        {page === 'dashboard' && <DashboardPage onNavigate={setPage} />}
        {page === 'workbench' && <WorkbenchPage />}
        {page === 'dag' && <DagBuilderPage />}
        {page === 'lab' && <LabPage />}
        {page === 'pipeline' && <PipelineMonitorPage />}
        {page === 'logs' && <LogsPage />}
        {page === 'settings' && <SettingsPage />}
        {page === 'help' && <HelpPage />}
      </Shell>
    </ConfigProvider>
  );
}
