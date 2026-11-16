import { Alert, Spin, Tabs, Steps } from 'antd';
import { LoadingOutlined, CheckCircleFilled } from '@ant-design/icons';
import ReactMarkdown from 'react-markdown';
import { formatRecipeMarkdown } from '../../utils/format';
import type { Recipe, ProgressState } from '../../types';

interface ResultDisplayProps {
  originalRecipe: Recipe | null;
  processedRecipe: Recipe | null;
  progress: ProgressState;
  statusMessage: string;
  statusType: 'info' | 'success' | 'error' | 'warning';
}

const CATEGORY_LABELS: Record<string, string> = {
  shape: '食材形状',
  temperature: '烹饪温度',
  time: '烹饪时间',
  ingredient_amount: '调味用量',
};

export default function ResultDisplay({
  originalRecipe,
  processedRecipe,
  progress,
  statusMessage,
  statusType,
}: ResultDisplayProps) {
  const renderStatus = () => {
    if (progress.isProcessing) {
      let progressText = '正在处理…';
      if (progress.currentStage === 'formatting') {
        progressText = '正在标准化食谱...';
      } else if (progress.currentStage === 'classifying') {
        progressText = `正在分类第 ${progress.currentStepIndex + 1} / ${progress.totalSteps} 步`;
      } else if (progress.currentStage === 'predicting') {
        const cats = progress.currentTaskCategory.map((c) => CATEGORY_LABELS[c] || c).join('、');
        progressText = `精细化第 ${progress.currentStepIndex + 1} / ${progress.totalSteps} 步（${cats}）`;
      }
      return <Alert type="info" message={progressText} icon={<LoadingOutlined />} showIcon />;
    }
    if (statusMessage) {
      return <Alert type={statusType} message={statusMessage} showIcon />;
    }
    return <Alert type="info" message="在左侧输入食谱信息，点击「开始处理」" showIcon />;
  };

  const renderStepProgress = () => {
    if (!progress.isProcessing && !processedRecipe) return null;

    const stepsToRender = processedRecipe?.steps || progress.completedSteps;
    if (stepsToRender.length === 0 && !progress.isProcessing) return null;

    const total = progress.totalSteps || stepsToRender.length;
    const items = Array.from({ length: total }, (_, i) => {
      const isCompleted = i < progress.completedSteps.length || (processedRecipe != null && i < processedRecipe.steps.length);
      const isCurrent = progress.isProcessing && i === progress.currentStepIndex && progress.currentStage !== 'formatting';

      let description = '';
      if (isCompleted) {
        const raw = processedRecipe?.steps[i] || progress.completedSteps[i] || '';
        description = raw.length > 28 ? raw.slice(0, 28) + '…' : raw;
      } else if (isCurrent) {
        description = progress.currentStage === 'classifying' ? '分类中...' : '精细化中...';
      }
      return {
        title: `步骤 ${i + 1}`,
        description,
        status: isCompleted ? 'finish' as const : isCurrent ? 'process' as const : 'wait' as const,
        icon: isCompleted
          ? <CheckCircleFilled style={{ color: 'var(--success)' }} />
          : isCurrent
          ? <LoadingOutlined />
          : undefined,
      };
    });

    return (
      <div style={{ marginBottom: 12, overflowX: 'auto' }}>
        <Steps size="small" items={items} />
      </div>
    );
  };

  const tabItems = [
    {
      key: 'original',
      label: '原始食谱',
      children: (
        <div style={{ padding: 16, minHeight: 200, overflowY: 'auto', background: '#fafafa', borderRadius: 8 }}>
          {originalRecipe ? (
            <ReactMarkdown>{formatRecipeMarkdown(originalRecipe)}</ReactMarkdown>
          ) : (
            <div className="empty-state">尚未输入食谱</div>
          )}
        </div>
      ),
    },
    {
      key: 'processed',
      label: '精细化食谱',
      children: (
        <div style={{ padding: 16, minHeight: 200, overflowY: 'auto', background: '#fafafa', borderRadius: 8 }}>
          {processedRecipe ? (
            <ReactMarkdown>{formatRecipeMarkdown(processedRecipe)}</ReactMarkdown>
          ) : progress.isProcessing && progress.completedSteps.length > 0 ? (
            <div>
              {progress.completedSteps.map((step, i) => (
                <div key={i} style={{ padding: '8px 12px', marginBottom: 8, background: '#f6ffed', borderRadius: 6, border: '1px solid #b7ebd6' }}>
                  <div style={{ fontSize: 11, color: '#8c8f', fontWeight: 500, marginBottom: 4 }}>步骤 {i + 1}</div>
                  <ReactMarkdown>{step}</ReactMarkdown>
                </div>
              ))}
              <div style={{ textAlign: 'center', padding: 16, color: '#999' }}>
                <Spin indicator={<LoadingOutlined />} /> 继续处理中...
              </div>
            </div>
          ) : (
            <div className="empty-state">处理完成后在此显示</div>
          )}
        </div>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 12 }}>{renderStatus()}</div>
      {renderStepProgress()}
      <Tabs items={tabItems} />
    </div>
  );
}
