import React from 'react';
import { chinese } from './presentation.js';

export function recipeSteps(value) {
  if (!value || typeof value !== 'object') return [];
  const steps = value.steps || value.recipeInstructions || [];
  return (Array.isArray(steps) ? steps : Object.values(steps).flat()).map(step => typeof step === 'string' ? step : step?.name).filter(step => typeof step === 'string');
}

export function comparisonRows(raw, refined) {
  const steps = recipeSteps(refined), originals = recipeSteps(raw);
  const report = Array.isArray(refined?._refine_report) ? refined._refine_report : Array.isArray(refined?.refine_report) ? refined.refine_report : [];
  const trusted = report.filter(row => row && typeof row.original === 'string' && typeof row.refined === 'string' && steps.includes(row.refined));
  return { originals, steps, report: trusted.map(row => ({ ...row, state: row.original === row.refined ? 'retained' : row.original === '' ? 'added' : 'changed' })) };
}

export function RefineComparison({ raw, refined }) {
  if (!refined) return <p className="muted">暂无精细化内容，不能生成前后对照。</p>;
  const { originals, steps, report } = comparisonRows(raw, refined);
  const exact = new Set(originals), reported = new Set(report.map(row => row.refined));
  const changed = report.filter(row => row.state === 'changed').length;
  return <section className="refine-diff"><header><div><span className="section-kicker">精细化内容对照</span><h3>{report.length ? '依据真实细化报告查看变化' : '按层内容并列展示'}</h3></div><span className="badge">{steps.length} 个精细化步骤</span></header>
    <div className="refine-metrics"><span><b>{(refined.ingredients || []).length}</b>食材记录</span><span><b>{steps.length}</b>细化步骤</span><span><b>{report.length ? changed : '—'}</b>{report.length ? '报告明确变化' : '无可信变化报告'}</span></div>
    {report.length ? <><p className="muted">下列原步骤来自真实细化报告，可能是标准化阶段文本，不强行与原始菜谱按序号匹配。</p><div className="refine-report-rows">{report.map((row, i) => <article className={`refine-report-row ${row.state}`} key={i}><div className="refine-row-label"><b>{String(i + 1).padStart(2, '0')}</b><span className="badge">{row.state === 'retained' ? '保留原步骤' : row.state === 'added' ? '报告明确新增' : '报告明确变化'}</span></div><div><small>报告原步骤</small><p className="literal-data">{row.state === 'changed' ? <del>{row.original}</del> : row.original || '报告原文为空'}</p></div><div><small>精细化步骤</small><p className="literal-data">{row.refined}</p>{Array.isArray(row.task_category) && <small>处理类别：{row.task_category.map(value => chinese(value, '其他处理')).join('、')}</small>}</div></article>)}</div>{steps.some(step => !reported.has(step)) && <p className="notice info">部分细化步骤没有可核实的报告映射，请以该层完整步骤为准；未强行标记新增或删除。</p>}</> : <p className="notice info">没有可信细化报告。以下是文本并列展示，仅能确认完全相同的文本保留，不按行号推断修改、新增或删除。</p>}
    <details className="section-space" open={!report.length}><summary>原始层与细化层全文</summary><div className="refine-side-by-side"><section><h4>原始菜谱内容</h4>{typeof raw === 'string' ? <pre className="raw-text literal-data">{raw}</pre> : originals.length ? <ol>{originals.map((step, i) => <li key={i}><p className="literal-data">{step}</p></li>)}</ol> : <p className="muted">原始层缺失或没有可识别的步骤列表。</p>}</section><section><h4>精细化内容</h4><ol>{steps.map((step, i) => <li key={i}><p className="literal-data">{step}</p>{!report.length && exact.has(step) && <span className="badge success">文本完全相同 · 保留</span>}</li>)}</ol></section></div></details>
  </section>;
}
