import type { useHomeData } from './Home/useHomeData';
import { ResourceGrid } from '../components/Home/ResourceGrid';
import { SectionHeading } from '../components/Home/SectionHeading';
import { StatusStrip } from '../components/Home/StatusStrip';

type HomeData = ReturnType<typeof useHomeData>;

export function HomeDashboard({ data }: { data: HomeData }) {
  return <section className="home-section home-dashboard" aria-labelledby="dashboard-heading">
    <SectionHeading eyebrow="WORKSPACE OVERVIEW" title="工作台概览" description="本机资源与服务状态" id="dashboard-heading" />
    <ResourceGrid resources={data.resources} />
    <StatusStrip serviceSummary={data.serviceSummary} runningTasks={data.runningTasks} onlineDevices={data.onlineDevices} />
    <p className="home-environment-note">Python 服务用于菜谱细化与工艺图谱，数据保存在当前浏览器。</p>
  </section>;
}
