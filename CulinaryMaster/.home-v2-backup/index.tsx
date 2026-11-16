import { ArrowRight, Settings, Users } from 'lucide-react';
import { Home as WorkspaceHome } from '../Home';
import type { SectionKey } from '../../types/routing';

interface HomeProps {
  onNavigate: (section: SectionKey) => void;
}

export function Home({ onNavigate }: HomeProps) {
  return <div className="home-entry-page">
    <section className="section-portals" aria-labelledby="portal-heading">
      <div className="home-section-heading"><div><span className="home-section-kicker">WORKSPACE</span><h2 id="portal-heading">选择工作区域</h2></div><p>用户操作与系统资源管理分区协作</p></div>
      <div className="portal-grid">
        <button className="portal-card user-portal" onClick={() => onNavigate('user')}>
          <span className="portal-icon"><Users size={25} /></span>
          <span className="portal-title">用户功能 <ArrowRight size={18} /></span>
          <span className="portal-description">使用烹饪工作流：视频转菜谱、流程图、工艺生成、智能问答与执行。</span>
          <span className="portal-list">视频转精细化菜谱　·　菜谱转知识图谱　·　工艺文件　·　执行中心</span>
        </button>
        <button className="portal-card admin-portal" onClick={() => onNavigate('admin')}>
          <span className="portal-icon"><Settings size={25} /></span>
          <span className="portal-title">管理功能 <ArrowRight size={18} /></span>
          <span className="portal-description">维护系统资源与本地数据，管理菜谱、视频、工艺文件和设备。</span>
          <span className="portal-list">菜谱库　·　视频库　·　工艺文件库　·　设备库</span>
        </button>
      </div>
    </section>
    <WorkspaceHome />
  </div>;
}
