import { useState } from 'react';
import { Button, Spin, Tag } from 'antd';
import { CheckCircleOutlined, WarningOutlined } from '@ant-design/icons';

interface DagVisualizationProps {
  dagImage: string | null;
  isProcessing: boolean;
  extractionData: { entities: any[]; relationships: any[]; stats?: any } | null;
}

export default function DagVisualization({ dagImage, isProcessing, extractionData }: DagVisualizationProps) {
  const [imageError, setImageError] = useState(false);
  const [showDetails, setShowDetails] = useState(false);

  if (isProcessing) {
    return (
      <div className="empty-state" style={{ minHeight: 300 }}>
        <Spin size="large" />
        <div style={{ marginTop: 12 }}>生成 DAG 图中...</div>
      </div>
    );
  }

  if (dagImage && !imageError) {
    return (
      <div>
        {showDetails && extractionData && (
          <div style={{ marginBottom: 12, padding: 12, background: '#f6ffed', borderRadius: 8, border: '1px solid #b7ebd6' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, fontSize: 13 }}>
              <div><strong>实体数量：</strong> <Tag color="blue">{extractionData.entities.length}</Tag></div>
              <div><strong>关系数量：</strong> <Tag color="green">{extractionData.relationships.length}</Tag></div>
            </div>
            {extractionData.stats && (
              <div style={{ marginTop: 8, fontSize: 12, color: '#666' }}>
                解析方法: {extractionData.stats.llm_enabled ? 'AI 模型' : '规则匹配'}
              </div>
            )}
          </div>
        )}

        <Button
          size="small"
          type="link"
          onClick={() => setShowDetails(!showDetails)}
          style={{ marginBottom: 8 }}
        >
          {showDetails ? '隐藏详情' : '显示详情'}
        </Button>

        <div style={{ background: '#fafafa', borderRadius: 8, padding: 8, border: '1px solid #eee', overflow: 'auto' }}>
          <img
            src={dagImage}
            alt="DAG Visualization"
            style={{ maxWidth: '100%', height: 'auto', display: 'block', margin: '0 auto' }}
            onError={() => setImageError(true)}
          />
        </div>

        <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
          <Button type="primary" href={dagImage} download="recipe_dag.png" style={{ flex: 1 }}>
            下载图片
          </Button>
          <Button style={{ flex: 1 }} onClick={() => window.open(dagImage, '_blank')}>
            新窗口打开
          </Button>
        </div>
      </div>
    );
  }

  if (imageError) {
    return (
      <div className="empty-state" style={{ minHeight: 200, color: 'var(--error)' }}>
        <WarningOutlined style={{ fontSize: 36, marginBottom: 8 }} />
        <div>图片加载失败</div>
        <Button size="small" style={{ marginTop: 8 }} onClick={() => setImageError(false)}>重试</Button>
      </div>
    );
  }

  return (
    <div className="empty-state" style={{ minHeight: 300 }}>
      <CheckCircleOutlined style={{ fontSize: 40, marginBottom: 12, opacity: 0.3 }} />
      <div>暂无 DAG 图</div>
      <div style={{ fontSize: 13, color: '#999' }}>在左侧输入菜谱并点击「生成 DAG 图」</div>
    </div>
  );
}
