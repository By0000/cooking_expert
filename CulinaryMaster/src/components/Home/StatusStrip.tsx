import { Activity, Bot, Database, PlayCircle } from 'lucide-react';

export function StatusStrip({ serviceSummary, runningTasks, onlineDevices }: { serviceSummary: string; runningTasks: number; onlineDevices: number }) {
  const statuses = [
    { label: 'Python 后端', value: serviceSummary, icon: Activity },
    { label: '智能处理', value: '本地样本', icon: Database },
    { label: '执行中的任务', value: `${runningTasks} 个`, icon: PlayCircle },
    { label: '在线设备', value: `${onlineDevices} 台`, icon: Bot },
  ];
  return <div className="home-status-strip">{statuses.map(({ label, value, icon: Icon }) => <div key={label}><Icon size={16} /><span>{label}</span><strong>{value}</strong></div>)}</div>;
}
