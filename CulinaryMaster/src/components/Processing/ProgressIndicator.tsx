import { AlertCircle, CheckCircle2, LoaderCircle } from 'lucide-react';

export type ProcessingStatus = 'idle' | 'processing' | 'success' | 'error';

interface ProgressIndicatorProps {
  status: ProcessingStatus;
  currentStage?: string;
  progress?: number;
  message?: string;
  error?: string;
}

export function ProgressIndicator({ status, currentStage, progress, message, error }: ProgressIndicatorProps) {
  if (status === 'idle' && !message && !error) return null;
  const percent = progress === undefined ? undefined : Math.min(100, Math.max(0, progress));
  return <div className={`processing-progress processing-progress-${status}`} role={status === 'error' ? 'alert' : 'status'}>
    <div className="processing-progress-head">
      {status === 'processing' && <LoaderCircle className="spin" size={19} />}
      {status === 'success' && <CheckCircle2 size={19} />}
      {status === 'error' && <AlertCircle size={19} />}
      <div><strong>{status === 'processing' ? '正在处理' : status === 'success' ? '处理完成' : status === 'error' ? '处理失败' : '等待开始'}</strong>{currentStage && <span>{currentStage}</span>}</div>
    </div>
    {percent !== undefined && status === 'processing' && <div className="processing-progress-track"><i style={{ width: `${percent}%` }} /></div>}
    {message && <p>{message}</p>}{error && <p className="processing-progress-error">{error}</p>}
  </div>;
}
