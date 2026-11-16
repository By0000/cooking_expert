import { useState } from 'react';
import { Row, Col, message } from 'antd';
import RecipeTextInput from './RecipeTextInput';
import DagVisualization from './DagVisualization';
import { c2dParseRecipe } from '../../services/api';
import type { ParseRecipeResponse } from '../../types';

export default function DagPage() {
  const [isProcessing, setIsProcessing] = useState(false);
  const [result, setResult] = useState<ParseRecipeResponse | null>(null);

  const handleSubmit = async (text: string) => {
    if (!text.trim()) {
      message.warning('请输入菜谱文本');
      return;
    }
    setIsProcessing(true);
    setResult(null);
    try {
      const data = await c2dParseRecipe(text);
      if (data.success) {
        setResult(data);
        message.success('DAG 图生成成功');
      } else {
        message.error(data.error || 'DAG 生成失败');
      }
    } catch (err: any) {
      message.error('请求失败: ' + (err.message || '未知错误'));
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <Row gutter={24}>
      <Col xs={24} md={12}>
        <div className="panel">
          <div className="panel-title">📝 苤谱文本输入</div>
          <RecipeTextInput onSubmit={handleSubmit} isProcessing={isProcessing} />
        </div>
      </Col>
      <Col xs={24} md={12}>
        <div className="panel">
          <div className="panel-title">🔗 DAG 可视化</div>
          <DagVisualization
            dagImage={result?.dag_image_url || null}
            isProcessing={isProcessing}
            extractionData={result ? { entities: result.entities, relationships: result.relationships, stats: result.stats } : null}
          />
        </div>
      </Col>
    </Row>
  );
}
