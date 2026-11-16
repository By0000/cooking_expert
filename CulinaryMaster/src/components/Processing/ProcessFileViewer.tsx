import { Download } from 'lucide-react';

interface ProcessFileViewerProps {
  title: string;
  content: string;
  steps: Array<{ id: string; name: string; actions: string[] }>;
  warnings: string[];
  onDownload: () => void;
}

export function ProcessFileViewer({ title, content, steps, warnings, onDownload }: ProcessFileViewerProps) {
  return <section className="processing-viewer processing-file-viewer">
    <header><div><span>PROCESS FILE</span><h2>{title}</h2><small>{steps.length} 个流程步骤 · {warnings.length} 项人工核对</small></div><button type="button" onClick={onDownload}><Download size={15} />下载工艺文件</button></header>
    {!!warnings.length && <div className="processing-warnings"><strong>人工核对项</strong><ul>{warnings.map((warning, index) => <li key={`${warning}-${index}`}>{warning}</li>)}</ul></div>}
    {!!steps.length && <div className="processing-call-list">{steps.map((step, index) => <article key={step.id}><b>{String(index + 1).padStart(2, '0')}</b><div><strong>{step.name}</strong>{!!step.actions.length && <small>{step.actions.join(' · ')}</small>}</div></article>)}</div>}
    <pre className="processing-file-content">{content}</pre>
  </section>;
}
