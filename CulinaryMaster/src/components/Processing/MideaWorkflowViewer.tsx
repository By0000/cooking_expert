import { Download } from 'lucide-react';
import type { MideaWorkflowStep } from '../../models/process';
import { Card, SectionTitle } from '../UI';
import '../../styles/midea-workflow.css';

export function MideaWorkflowViewer({ title, steps, warnings, onDownload }: {
  title: string; steps: MideaWorkflowStep[]; warnings: string[]; onDownload: () => void;
}) {
  return <Card className="process-content-card midea-workflow-viewer">
    <SectionTitle title={title} hint={`${steps.length} 个微蒸烤工作流步骤`} action={<button type="button" className="btn secondary" onClick={onDownload}><Download size={15} /> 下载 JSON</button>} />
    {warnings.length > 0 && <div className="dispatch-device-warning"><strong>人工核对</strong><ul>{warnings.map((warning, index) => <li key={`${index}-${warning}`}>{warning}</li>)}</ul></div>}
    {!steps.length ? <p className="workspace-note">当前文件没有工作流步骤。</p> : <ol className="midea-workflow-list">{steps.map(step => <li key={step.step_id}>
      <div><strong>{step.step_id} · {step.action}</strong><span>{step.executor}{step.requires_confirmation ? ' · 需人工确认' : ''}</span></div>
      <p>{step.instruction}</p>
      <dl>{step.parameters.mode && <><dt>模式</dt><dd>{step.parameters.mode}</dd></>}{step.parameters.temperature_c != null && <><dt>温度</dt><dd>{step.parameters.temperature_c}℃</dd></>}{step.parameters.duration_seconds != null && <><dt>时长</dt><dd>{step.parameters.duration_seconds} 秒</dd></>}{step.parameters.note && <><dt>备注</dt><dd>{step.parameters.note}</dd></>}</dl>
    </li>)}</ol>}
  </Card>;
}
