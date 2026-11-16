import DagPage from '../components/cooking2dag/DagPage';

export default function DagBuilderPage() {
  return (
    <>
      <div className="ds-page-hero">
        <div className="ds-ph-icon green">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="12" cy="18" r="3"/>
            <line x1="8" y1="8" x2="11" y2="15"/><line x1="16" y1="8" x2="13" y2="15"/>
          </svg>
        </div>
        <div>
          <div className="ds-ph-title">DAG 工艺图谱生成器</div>
          <div className="ds-ph-sub">Directed Acyclic Graph Builder · 自动生成工艺流程依赖关系</div>
          <div className="ds-ph-tags">
            <span className="ds-ph-tag">MODULE 02</span>
            <span className="ds-ph-tag">11 节点 · 13 边</span>
            <span className="ds-ph-tag">关键路径 12:30</span>
          </div>
        </div>
        <div className="ds-ph-actions">
          <button className="ds-btn ds-btn-ghost">导出 SVG</button>
          <button className="ds-btn ds-btn-blue">保存图谱</button>
        </div>
      </div>

      <div className="ds-card" style={{ padding: 24 }}>
        <DagPage />
      </div>
    </>
  );
}
