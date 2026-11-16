import { useState, useRef } from 'react';
import { Button, Collapse, Input, Select, Slider, Steps, Alert, Row, Col, message, Tag } from 'antd';
import {
  LoadingOutlined,
  CheckCircleFilled,
  EditOutlined,
  ApartmentOutlined,
  CodeOutlined,
  RocketOutlined,
  CopyOutlined,
  CheckOutlined,
} from '@ant-design/icons';
import ReactMarkdown from 'react-markdown';
import { r2cStreamProcess, c2dParseRecipe, d2iRunFullPipeline } from '../../services/api';
import { formatRecipeMarkdown, recipeToText, toRawDag } from '../../utils/format';
import { EXAMPLE_RECIPES } from '../../services/examples';
import type { Recipe, ProgressState, ParseRecipeResponse, PipelineResult, Entity, Relationship } from '../../types';

type PipelineStage = 'idle' | 'refining' | 'generating-dag' | 'generating-instruction' | 'complete' | 'error';

interface StageResult {
  refinedRecipe: Recipe | null;
  dagResult: ParseRecipeResponse | null;
  instructionResult: PipelineResult | null;
}

export default function FullPipelinePage() {
  // 输入状态
  const [name, setName] = useState('');
  const [ingredientsText, setIngredientsText] = useState('');
  const [stepsText, setStepsText] = useState('');
  const [selectedExample, setSelectedExample] = useState<string | undefined>(undefined);
  const [modelName, setModelName] = useState('qwen-max');
  const [temperature, setTemperature] = useState(0.7);
  const [M, setM] = useState(3);
  const [K, setK] = useState('{"锅": 1, "铲子": 1, "刀": 1, "砧板": 1, "盆": 1}');

  // 管线状态
  const [stage, setStage] = useState<PipelineStage>('idle');
  const [progress, setProgress] = useState<ProgressState>({
    isProcessing: false, currentStage: null, currentStepIndex: 0, totalSteps: 0,
    currentStepDescription: '', currentTaskCategory: [], completedSteps: [], error: null,
  });
  const [stageResults, setStageResults] = useState<StageResult>({
    refinedRecipe: null, dagResult: null, instructionResult: null,
  });
  const [errorMsg, setErrorMsg] = useState('');
  const [copied, setCopied] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const loadExample = () => {
    if (!selectedExample) return;
    const recipe = EXAMPLE_RECIPES.find((r) => r.name === selectedExample);
    if (recipe) {
      setName(recipe.name);
      setIngredientsText(recipe.ingredients.join('\n'));
      setStepsText(recipe.steps.join('\n'));
    }
  };

  const stepsConfig = [
    { title: '菜谱精细化', icon: <EditOutlined /> },
    { title: 'DAG 图生成', icon: <ApartmentOutlined /> },
    { title: '指令生成', icon: <CodeOutlined /> },
  ];

  const getStepsStatus = (index: number): 'wait' | 'process' | 'finish' | 'error' => {
    if (stage === 'error') return index === getStageIndex(stage) ? 'error' : 'wait';
    const currentIdx = getStageIndex(stage);
    if (index < currentIdx) return 'finish';
    if (index === currentIdx) return stage === 'complete' ? 'finish' : 'process';
    return 'wait';
  };

  const getStageIndex = (s: PipelineStage): number => {
    switch (s) {
      case 'refining': return 0;
      case 'generating-dag': return 1;
      case 'generating-instruction': return 2;
      case 'complete': return 3;
      default: return -1;
    }
  };

  const handleRun = async () => {
    const trimmedName = name.trim();
    const trimmedIngredients = ingredientsText.trim();
    const trimmedSteps = stepsText.trim();
    if (!trimmedName || !trimmedIngredients || !trimmedSteps) {
      message.warning('请填写完整的菜谱信息');
      return;
    }

    const ingredients = trimmedIngredients.split('\n').map((s) => s.trim()).filter(Boolean);
    const steps = trimmedSteps.split('\n').map((s) => s.trim()).filter(Boolean);
    const recipe: Recipe = { name: trimmedName, ingredients, steps };

    const results: StageResult = { refinedRecipe: null, dagResult: null, instructionResult: null };
    setStageResults(results);
    setErrorMsg('');
    setCopied(false);

    // ============ Stage 1: 菜谱精细化 ============
    setStage('refining');
    setProgress({ isProcessing: true, currentStage: null, currentStepIndex: 0, totalSteps: 0,
      currentStepDescription: '', currentTaskCategory: [], completedSteps: [], error: null });

    try {
      const refinedRecipe = await new Promise<Recipe>((resolve, reject) => {
        const controller = r2cStreamProcess(
          { recipe, model_type: 'tongyi', model_name: modelName, temperature },
          (event) => { setProgress((p) => ({ ...p, totalSteps: event.total_steps })); },
          (event) => { setProgress((p) => ({
            ...p, currentStage: event.stage, currentStepIndex: event.step_index,
            totalSteps: event.total_steps, currentStepDescription: event.step_description,
            currentTaskCategory: event.task_category || [],
            completedSteps: event.stage === 'step_complete' && event.completed_step
              ? [...p.completedSteps, event.completed_step] : p.completedSteps,
          })); },
          (event) => { resolve({ name: event.name, ingredients: event.ingredients, steps: event.steps }); },
          (error) => { reject(new Error(error)); },
        );
        abortRef.current = controller;
      });

      results.refinedRecipe = refinedRecipe;
      setStageResults({ ...results });
    } catch (err: any) {
      setErrorMsg(`阶段 1 失败: ${err.message}`);
      setStage('error');
      return;
    }

    // ============ Stage 2: DAG 生成 ============
    setStage('generating-dag');
    setProgress({ isProcessing: true, currentStage: null, currentStepIndex: 0, totalSteps: 0,
      currentStepDescription: '正在生成 DAG 图...', currentTaskCategory: [], completedSteps: [], error: null });

    try {
      const recipeText = recipeToText(results.refinedRecipe!);
      const dagResponse = await c2dParseRecipe(recipeText);
      if (!dagResponse.success) {
        throw new Error(dagResponse.error || 'DAG 生成失败');
      }
      results.dagResult = dagResponse;
      setStageResults({ ...results });
    } catch (err: any) {
      setErrorMsg(`阶段 2 失败: ${err.message}`);
      setStage('error');
      return;
    }

    // ============ Stage 3: 指令生成 ============
    setStage('generating-instruction');
    setProgress((p) => ({ ...p, currentStepDescription: '正在生成执行指令...' }));

    try {
      const kParsed = JSON.parse(K);
      const rawDag = toRawDag(
        results.dagResult!.entities as Entity[],
        results.dagResult!.relationships as Relationship[],
        recipe.name,
      );
      const response = await d2iRunFullPipeline(rawDag, { M, K: kParsed });
      if (!response.success) {
        throw new Error(response.message || '指令生成失败');
      }
      results.instructionResult = response.data;
      setStageResults({ ...results });
      setStage('complete');
      message.success('全流程处理完成');
    } catch (err: any) {
      setErrorMsg(`阶段 3 失败: ${err.message}`);
      setStage('error');
      return;
    }

    setProgress((p) => ({ ...p, isProcessing: false }));
  };

  const handleCopy = async () => {
    if (!stageResults.instructionResult) return;
    try {
      await navigator.clipboard.writeText(stageResults.instructionResult.sequence_text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch { /* ignore */ }
  };

  const isRunning = stage !== 'idle' && stage !== 'complete' && stage !== 'error';

  const collapseItems = [
    {
      key: 'stage1',
      label: (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <EditOutlined style={{ color: stageResults.refinedRecipe ? '#52c41a' : '#999' }} />
          <span style={{ fontWeight: 600 }}>Stage 1: 精细化菜谱</span>
          {stageResults.refinedRecipe && (
            <Tag color="success" style={{ marginLeft: 8 }}>
              {stageResults.refinedRecipe.steps.length} 步
            </Tag>
          )}
          {stage === 'refining' && <LoadingOutlined spin style={{ marginLeft: 8, color: '#1677ff' }} />}
        </div>
      ),
      children: stageResults.refinedRecipe ? (
        <div style={{ padding: 8, background: '#fafafa', borderRadius: 8 }}>
          <ReactMarkdown>{formatRecipeMarkdown(stageResults.refinedRecipe)}</ReactMarkdown>
        </div>
      ) : (
        <div style={{ textAlign: 'center', padding: 20, color: '#999' }}>等待处理...</div>
      ),
    },
    {
      key: 'stage2',
      label: (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <ApartmentOutlined style={{ color: stageResults.dagResult ? '#52c41a' : '#999' }} />
          <span style={{ fontWeight: 600 }}>Stage 2: DAG 图</span>
          {stageResults.dagResult && (
            <>
              <Tag color="blue">{stageResults.dagResult.entities.length} 实体</Tag>
              <Tag color="cyan">{stageResults.dagResult.relationships.length} 关系</Tag>
            </>
          )}
          {stage === 'generating-dag' && <LoadingOutlined spin style={{ marginLeft: 8, color: '#1677ff' }} />}
        </div>
      ),
      children: stageResults.dagResult && stageResults.dagResult.dag_image_url ? (
        <div>
          <img
            src={stageResults.dagResult.dag_image_url}
            alt="DAG"
            style={{ maxWidth: '100%', borderRadius: 8, border: '1px solid #eee' }}
          />
        </div>
      ) : (
        <div style={{ textAlign: 'center', padding: 20, color: '#999' }}>等待处理...</div>
      ),
    },
    {
      key: 'stage3',
      label: (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <CodeOutlined style={{ color: stageResults.instructionResult ? '#52c41a' : '#999' }} />
          <span style={{ fontWeight: 600 }}>Stage 3: 执行指令</span>
          {stageResults.instructionResult && (
            <>
              <Tag color="orange">{stageResults.instructionResult.schedule_stats.total_blocks} 步骤</Tag>
              <Tag color="purple">并行度 {stageResults.instructionResult.schedule_stats.max_parallelism}</Tag>
            </>
          )}
          {stage === 'generating-instruction' && <LoadingOutlined spin style={{ marginLeft: 8, color: '#1677ff' }} />}
          {stageResults.instructionResult && (
            <Button
              size="small"
              type="text"
              icon={copied ? <CheckOutlined /> : <CopyOutlined />}
              onClick={(e) => { e.stopPropagation(); handleCopy(); }}
              style={{ marginLeft: 'auto' }}
            >
              {copied ? '已复制' : '复制'}
            </Button>
          )}
        </div>
      ),
      children: stageResults.instructionResult ? (
        <div className="code-editor-wrap">
          <div className="code-editor-header">
            <span className="dot red"></span>
            <span className="dot yellow"></span>
            <span className="dot green"></span>
            <span className="filename">pipeline.py</span>
          </div>
          <pre style={{
            padding: 12, margin: 0, color: '#cdd6f4', fontSize: 13, lineHeight: 1.6,
            fontFamily: '"JetBrains Mono", "Fira Code", Monaco, monospace',
            whiteSpace: 'pre-wrap', wordBreak: 'break-word', background: '#1e1e2e',
            maxHeight: 400, overflow: 'auto',
          }}>
            <code>{stageResults.instructionResult.sequence_text}</code>
          </pre>
        </div>
      ) : (
        <div style={{ textAlign: 'center', padding: 20, color: '#999' }}>等待处理...</div>
      ),
    },
  ];

  // 确定默认展开的面板
  const activeKeys = stage === 'complete'
    ? ['stage3']
    : stage === 'refining' ? ['stage1']
    : stage === 'generating-dag' ? ['stage2']
    : stage === 'generating-instruction' ? ['stage3']
    : [];

  return (
    <div>
      {/* 输入区 */}
      <div className="panel" style={{ marginBottom: 20 }}>
        <Row gutter={24}>
          <Col xs={24} md={16}>
            <div className="panel-title">📝 输入食谱</div>
            <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
              <Select
                style={{ flex: 1 }}
                placeholder="选择示例食谱"
                value={selectedExample}
                onChange={setSelectedExample}
                options={EXAMPLE_RECIPES.map((r) => ({ label: r.name, value: r.name }))}
                allowClear
              />
              <Button onClick={loadExample} disabled={!selectedExample}>加载</Button>
            </div>
            <Row gutter={12}>
              <Col span={24} style={{ marginBottom: 8 }}>
                <Input placeholder="菜谱名称" value={name} onChange={(e) => setName(e.target.value)} disabled={isRunning} />
              </Col>
              <Col span={12}>
                <Input.TextArea rows={4} placeholder="食材列表（每行一项）" value={ingredientsText} onChange={(e) => setIngredientsText(e.target.value)} disabled={isRunning} />
              </Col>
              <Col span={12}>
                <Input.TextArea rows={4} placeholder="烹饪步骤（每行一步）" value={stepsText} onChange={(e) => setStepsText(e.target.value)} disabled={isRunning} />
              </Col>
            </Row>
          </Col>
          <Col xs={24} md={8}>
            <div className="panel-title">⚙️ 参数设置</div>
            <div style={{ marginBottom: 8 }}>
              <label style={{ fontSize: 13, color: '#666' }}>模型</label>
              <Select style={{ width: '100%', marginTop: 4 }} value={modelName} onChange={setModelName} disabled={isRunning}
                options={[
                  { label: 'qwen-max', value: 'qwen-max' },
                  { label: 'qwen-long', value: 'qwen-long' },
                  { label: 'qwen-plus', value: 'qwen-plus' },
                ]}
              />
            </div>
            <div style={{ marginBottom: 8 }}>
              <label style={{ fontSize: 13, color: '#666' }}>温度: {temperature}</label>
              <Slider min={0} max={2} step={0.1} value={temperature} onChange={setTemperature} disabled={isRunning} marks={{ 0: '0', 0.7: '0.7', 2: '2' }} />
            </div>
            <div style={{ marginBottom: 8 }}>
              <label style={{ fontSize: 13, color: '#666' }}>执行机构 (M)</label>
              <Input type="number" min={1} max={10} value={M} onChange={(e) => setM(Number(e.target.value))} disabled={isRunning} style={{ marginTop: 4 }} />
            </div>
            <div>
              <label style={{ fontSize: 13, color: '#666' }}>工具约束 (K)</label>
              <Input.TextArea rows={2} value={K} onChange={(e) => setK(e.target.value)} disabled={isRunning} style={{ marginTop: 4, fontFamily: 'monospace', fontSize: 12 }} />
            </div>
          </Col>
        </Row>
        <Button
          type="primary"
          size="large"
          block
          icon={<RocketOutlined />}
          loading={isRunning}
          onClick={handleRun}
          style={{ marginTop: 16 }}
        >
          {isRunning ? '处理中...' : '开始全流程处理'}
        </Button>
      </div>

      {/* 状态栏 */}
      {stage !== 'idle' && (
        <div className="pipeline-steps">
          <Steps
            items={stepsConfig.map((s, i) => ({
              ...s,
              status: getStepsStatus(i),
              icon: getStepsStatus(i) === 'finish'
                ? <CheckCircleFilled style={{ color: '#52c41a' }} />
                : getStepsStatus(i) === 'process'
                ? <LoadingOutlined spin />
                : s.icon,
            }))}
          />
        </div>
      )}

      {/* 错误提示 */}
      {stage === 'error' && (
        <Alert type="error" message={errorMsg} showIcon style={{ marginBottom: 16 }} />
      )}

      {/* 流式进度 */}
      {stage === 'refining' && progress.isProcessing && (
        <Alert
          type="info"
          message={progress.currentStepDescription || '正在精细化处理...'}
          icon={<LoadingOutlined />}
          showIcon
          style={{ marginBottom: 16 }}
        />
      )}

      {/* 结果展示区 - 折叠面板 */}
      {stage !== 'idle' && (
        <Collapse
          defaultActiveKey={activeKeys}
          activeKey={activeKeys}
          items={collapseItems}
          style={{ background: 'transparent' }}
        />
      )}
    </div>
  );
}
