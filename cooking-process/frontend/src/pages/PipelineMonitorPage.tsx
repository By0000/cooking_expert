import FullPipelinePage from '../components/fullpipeline/FullPipelinePage';

export default function PipelineMonitorPage() {
  return (
    <>
      <div className="ds-page-hero">
        <div className="ds-ph-icon purple">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
            <polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>
          </svg>
        </div>
        <div>
          <div className="ds-ph-title">全流程自动化监控</div>
          <div className="ds-ph-sub">End-to-End Pipeline Observation · 实时跟踪三阶段自动化产物</div>
          <div className="ds-ph-tags">
            <span className="ds-ph-tag">MODULE 04</span>
            <span className="ds-ph-tag" style={{ background: '#dbeafe', color: 'var(--blue)' }}>端到端处理</span>
          </div>
        </div>
        <div className="ds-ph-actions">
          <button className="ds-btn ds-btn-primary">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"><polygon points="5 3 19 12 5 21 5 3"/></svg>
            启动新任务
          </button>
        </div>
      </div>

      <div className="ds-card" style={{ padding: 24 }}>
        <FullPipelinePage />
      </div>
    </>
  );
}
