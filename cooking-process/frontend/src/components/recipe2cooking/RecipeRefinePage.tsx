import { useState, useRef } from 'react';
import { Row, Col, message } from 'antd';
import InputForm from './InputForm';
import ResultDisplay from './ResultDisplay';
import { r2cStreamProcess } from '../../services/api';
import type { Recipe, ProgressState } from '../../types';

const initialProgress: ProgressState = {
  isProcessing: false,
  currentStage: null,
  currentStepIndex: 0,
  totalSteps: 0,
  currentStepDescription: '',
  currentTaskCategory: [],
  completedSteps: [],
  error: null,
};

export default function RecipeRefinePage() {
  const [originalRecipe, setOriginalRecipe] = useState<Recipe | null>(null);
  const [processedRecipe, setProcessedRecipe] = useState<Recipe | null>(null);
  const [statusMessage, setStatusMessage] = useState('');
  const [statusType, setStatusType] = useState<'info' | 'success' | 'error' | 'warning'>('info');
  const [progress, setProgress] = useState<ProgressState>(initialProgress);
  const abortRef = useRef<AbortController | null>(null);

  const handleProcess = (recipe: Recipe, settings: { model_name: string; temperature: number }) => {
    if (abortRef.current) abortRef.current.abort();

    setOriginalRecipe(recipe);
    setProcessedRecipe(null);
    setStatusMessage('');
    setStatusType('info');
    setProgress({ ...initialProgress, isProcessing: true });

    const controller = r2cStreamProcess(
      { recipe, model_type: 'tongyi', ...settings },
      (event) => {
        setProgress((p) => ({ ...p, totalSteps: event.total_steps }));
      },
      (event) => {
        setProgress((p) => ({
          ...p,
          currentStage: event.stage,
          currentStepIndex: event.step_index,
          totalSteps: event.total_steps,
          currentStepDescription: event.step_description,
          currentTaskCategory: event.task_category || [],
          completedSteps: event.stage === 'step_complete' && event.completed_step
            ? [...p.completedSteps, event.completed_step]
            : p.completedSteps,
        }));
      },
      (event) => {
        const recipe: Recipe = { name: event.name, ingredients: event.ingredients, steps: event.steps };
        setProcessedRecipe(recipe);
        setStatusMessage('食谱处理完成');
        setStatusType('success');
        setProgress((p) => ({ ...p, isProcessing: false }));
        message.success('食谱精细化处理完成');
      },
      (error) => {
        setStatusMessage(error);
        setStatusType('error');
        setProgress((p) => ({ ...p, isProcessing: false, error }));
        message.error(error);
      },
    );

    abortRef.current = controller;
  };

  return (
    <Row gutter={24}>
      <Col xs={24} md={12}>
        <div className="panel">
          <div className="panel-title">📝 输入食谱</div>
          <InputForm onProcess={handleProcess} isLoading={progress.isProcessing} />
        </div>
      </Col>
      <Col xs={24} md={12}>
        <div className="panel">
          <div className="panel-title">📊 处理结果</div>
          <ResultDisplay
            originalRecipe={originalRecipe}
            processedRecipe={processedRecipe}
            progress={progress}
            statusMessage={statusMessage}
            statusType={statusType}
          />
        </div>
      </Col>
    </Row>
  );
}
