interface ResultComparisonProps {
  originalSteps: string[];
  refinedSteps: string[];
}

export function ResultComparison({ originalSteps, refinedSteps }: ResultComparisonProps) {
  const rows = Array.from({ length: Math.max(originalSteps.length, refinedSteps.length) }, (_, index) => ({ original: originalSteps[index], refined: refinedSteps[index] }));
  return <section className="processing-comparison"><div className="processing-section-heading"><div><span>RESULT COMPARISON</span><h2>处理前后对照</h2></div><small>{rows.filter(row => row.original !== row.refined).length} 项步骤有变化</small></div>
    <div className="processing-comparison-rows">{rows.map((row, index) => <article key={index}><b>{String(index + 1).padStart(2, '0')}</b><p>{row.original ?? '—'}</p><p className={row.original !== row.refined ? 'changed' : ''}>{row.refined ?? '—'}</p></article>)}</div>
    {!rows.length && <p className="workspace-note">精细化结果生成后会显示步骤对照。</p>}
  </section>;
}
