import React, { useEffect, useState } from 'react';
import { Alert, App as AntApp, Button, ConfigProvider } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import MainLayout from './layouts/MainLayout.jsx';
import Dashboard from './pages/Dashboard.jsx';
import Records from './pages/Records.jsx';
import RecordDetail from './pages/RecordDetail.jsx';
import KnowledgeGraph from './pages/KnowledgeGraph.jsx';
import RecycleBin from './pages/RecycleBin.jsx';
import { request } from './api/client.js';
import { health } from './api/recipes.js';

function readRoute() {
  const hash = location.hash.slice(1), [page, key] = hash.split('?');
  const valid = ['dashboard', 'raw', 'refined', 'process', 'device', 'graphs', 'recycle'];
  return { page: valid.includes(page) ? page : 'dashboard', key: key ? new URLSearchParams(key).get('record') : null };
}
export default function App() {
  const [route, setRoute] = useState(readRoute), [connected, setConnected] = useState(false), [refreshToken, setRefreshToken] = useState(0), [healthError, setHealthError] = useState('');
  const [returnPage, setReturnPage] = useState(null);
  const [devices, setDevices] = useState({});
  const check = async () => { try { const [, catalogue] = await Promise.all([health(), request('/api/devices')]); setDevices(catalogue.devices); setConnected(true); setHealthError(''); } catch (e) { setConnected(false); setHealthError(e.message); } };
  useEffect(() => { check(); const interval = setInterval(check, 30000); const listener = () => setRoute(readRoute()); window.addEventListener('hashchange', listener); return () => { clearInterval(interval); window.removeEventListener('hashchange', listener); }; }, []);
  const canNavigate = () => window.dispatchEvent(new Event('ckbms:before-navigate', { cancelable: true }));
  const navigate = page => { if (canNavigate()) location.hash = page; };
  const open = (page, key) => { if (!canNavigate()) return; if (!route.key) setReturnPage(route.page); location.hash = `${page}?record=${encodeURIComponent(key)}`; };
  const back = () => navigate(returnPage || route.page);
  return <ConfigProvider locale={zhCN} theme={{ token: { colorPrimary: '#147d86', colorInfo: '#147d86', borderRadius: 7, fontFamily: '"Microsoft YaHei", "Noto Sans SC", sans-serif', colorText: '#243c4c', colorBgLayout: '#f2f5f8', colorBorderSecondary: '#e8eef2', controlHeight: 36 }, components: { Table: { headerBg: '#f7f9fb', headerColor: '#708392', cellPaddingBlock: 15 }, Menu: { darkItemBg: '#102f43', darkItemSelectedBg: '#1d5367' } } }}><AntApp><MainLayout page={route.page} onNavigate={navigate} connected={connected}>
    {healthError && <Alert className="section-bottom" type="error" title="业务后端未连接" description={`${healthError} 请核对环境变量中的代理地址，详见 README。`} action={<Button onClick={check}>重试连接</Button>} showIcon/>}
    <div hidden={Boolean(route.key)}>
      {route.page === 'dashboard' && <Dashboard catalogue={devices} onNavigate={navigate} connected={connected}/>}
      {['raw', 'refined', 'process', 'device'].includes(route.page) && <Records catalogue={devices} key={route.page} layer={route.page} onOpen={open} refreshToken={refreshToken}/>}
      {route.page === 'graphs' && <KnowledgeGraph/>}
      {route.page === 'recycle' && <RecycleBin onOpen={open} refreshToken={refreshToken}/>}
    </div>
    {route.key && <RecordDetail key={`${route.page}:${route.key}`} layer={route.page} recordKey={route.key} onBack={back} onOpen={open} onChanged={() => setRefreshToken(n => n + 1)}/>}
  </MainLayout></AntApp></ConfigProvider>;
}
