import { useEffect, useState } from 'react';
import { BookOpenText, Bot, FileCog, PlayCircle, Sparkles, Video } from 'lucide-react';
import { loadRecipes } from '../../services/recipeStore';
import { loadVideos } from '../../services/videoStore';
import { loadDevices } from '../../services/deviceStore';
import { loadProcesses } from '../../services/processStore';
import { useExecutionTasks } from '../../services/useExecutionTasks';
import { simulationRefreshEvent } from '../../services/simulation/simulationEventBus';
import { getLocalServices, startLocalServices, type LocalServiceStatus } from '../../services/localServices';

export function useHomeData() {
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
  return {
    tasks, servicePhase, serviceMessage, serviceStatuses, serviceSummary, resources, recentTasks,
    runningTasks: tasks.filter(item => item.status === 'running').length,
    onlineDevices: devices.filter(item => item.status === 'online').length,
    handleStartServices,
  };
}
