import RecipeRefinePage from '../components/recipe2cooking/RecipeRefinePage';

export default function WorkbenchPage() {
  return (
    <>
      <div className="ds-page-hero">
        <div className="ds-ph-icon blue">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/><line x1="9" y1="13" x2="15" y2="13"/><line x1="9" y1="17" x2="15" y2="17"/>
          </svg>
        </div>
        <div>
          <div className="ds-ph-title">菜谱精细化工作台</div>
          <div className="ds-ph-sub">Recipe Refinement Workbench · 将非结构化菜谱文本解析为结构化数据</div>
          <div className="ds-ph-tags">
            <span className="ds-ph-tag">MODULE 01</span>
            <span className="ds-ph-tag">culinary-llm-7b</span>
            <span className="ds-ph-tag">12 个内置案例</span>
          </div>
        </div>
        <div className="ds-ph-actions">
          <button className="ds-btn ds-btn-ghost">历史记录</button>
        </div>
      </div>

      <div className="ds-card" style={{ padding: 24 }}>
        <RecipeRefinePage />
      </div>
    </>
  );
}
