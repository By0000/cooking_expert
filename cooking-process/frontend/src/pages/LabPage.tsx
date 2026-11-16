import InstructionPage from '../components/dag2instruction/InstructionPage';

export default function LabPage() {
  return (
    <>
      <div className="ds-page-hero">
        <div className="ds-ph-icon orange">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>
          </svg>
        </div>
        <div>
          <div className="ds-ph-title">执行指令生成实验室</div>
          <div className="ds-ph-sub">Instruction Synthesis Lab · DAG 转化为 Python 可执行流水线</div>
          <div className="ds-ph-tags">
            <span className="ds-ph-tag">MODULE 03</span>
            <span className="ds-ph-tag">Python 3.11</span>
            <span className="ds-ph-tag">最大并行度 3</span>
          </div>
        </div>
        <div className="ds-ph-actions">
          <button className="ds-btn ds-btn-ghost">运行测试</button>
          <button className="ds-btn ds-btn-blue">部署到流水线</button>
        </div>
      </div>

      <div className="ds-card" style={{ padding: 24 }}>
        <InstructionPage />
      </div>
    </>
  );
}
