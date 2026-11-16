import { useHomeData } from './useHomeData';
import { HomeDashboard } from '../Home';
import { HeroSection } from '../../components/Home/HeroSection';
import { NumberCard } from '../../components/Home/NumberCard';
import { SectionHeading } from '../../components/Home/SectionHeading';
import type { SectionKey } from '../../types/routing';
import { Settings, Users } from 'lucide-react';

interface HomeProps {
  onNavigate: (section: SectionKey) => void;
}

export function Home({ onNavigate }: HomeProps) {
  const data = useHomeData();
  return <div className="home-entry-page home-v2">
    <HeroSection data={data} />
    <section className="home-section home-workspaces" aria-labelledby="portal-heading">
      <SectionHeading eyebrow="WORKSPACE" title="选择工作区域" description="用户操作与系统资源管理分区协作" id="portal-heading" />
      <div className="home-number-grid">
        <NumberCard number="01" icon={Users} title="用户功能" description="使用烹饪工作流：视频转菜谱、流程图、工艺生成、智能问答与执行。" cta="进入用户工作区" tone="peach" onClick={() => onNavigate('user')} />
        <NumberCard number="02" icon={Settings} title="管理功能" description="维护系统资源与本地数据，管理菜谱、视频、工艺文件和设备。" cta="进入资源管理" tone="sage" onClick={() => onNavigate('admin')} />
      </div>
    </section>
    <HomeDashboard data={data} />
  </div>;
}
