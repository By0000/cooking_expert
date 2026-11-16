import { useState } from 'react';
import { Button, Input, Select, Slider, Collapse, Divider } from 'antd';
import { EXAMPLE_RECIPES } from '../../services/examples';
import type { Recipe } from '../../types';

interface InputFormProps {
  onProcess: (recipe: Recipe, settings: { model_name: string; temperature: number }) => void;
  isLoading: boolean;
}

export default function InputForm({ onProcess, isLoading }: InputFormProps) {
  const [name, setName] = useState('');
  const [ingredientsText, setIngredientsText] = useState('');
  const [stepsText, setStepsText] = useState('');
  const [selectedExample, setSelectedExample] = useState<string | undefined>(undefined);
  const [modelName, setModelName] = useState('qwen-max');
  const [temperature, setTemperature] = useState(0.7);
  const [error, setError] = useState('');

  const handleLoadExample = () => {
    if (!selectedExample) return;
    const recipe = EXAMPLE_RECIPES.find((r) => r.name === selectedExample);
    if (recipe) {
      setName(recipe.name);
      setIngredientsText(recipe.ingredients.join('\n'));
      setStepsText(recipe.steps.join('\n'));
      setError('');
    }
  };

  const handleProcess = () => {
    const trimmedName = name.trim();
    const trimmedIngredients = ingredientsText.trim();
    const trimmedSteps = stepsText.trim();
    if (!trimmedName) { setError('请输入菜谱名称'); return; }
    if (!trimmedIngredients) { setError('请输入食材列表'); return; }
    if (!trimmedSteps) { setError('请输入烹饪步骤'); return; }
    setError('');
    const ingredients = trimmedIngredients.split('\n').map((s) => s.trim()).filter(Boolean);
    const steps = trimmedSteps.split('\n').map((s) => s.trim()).filter(Boolean);
    onProcess({ name: trimmedName, ingredients, steps }, { model_name: modelName, temperature });
  };

  return (
    <div>
      <div style={{ marginBottom: 12 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 4, color: 'var(--text-secondary)' }}>加载示例</label>
        <div style={{ display: 'flex', gap: 8 }}>
          <Select
            style={{ flex: 1 }}
            placeholder="选择示例食谱"
            value={selectedExample}
            onChange={setSelectedExample}
            options={EXAMPLE_RECIPES.map((r) => ({ label: r.name, value: r.name }))}
            allowClear
          />
          <Button onClick={handleLoadExample} disabled={!selectedExample}>加载</Button>
        </div>
      </div>

      <Divider style={{ margin: '12px 0' }} />

      <div style={{ marginBottom: 12 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 4, color: 'var(--text-secondary)' }}>菜谱名称</label>
        <Input placeholder="如：宫保鸡丁" value={name} onChange={(e) => setName(e.target.value)} />
      </div>

      <div style={{ marginBottom: 12 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 4, color: 'var(--text-secondary)' }}>
          食材列表 <span style={{ fontWeight: 400, color: 'var(--text-tertiary)' }}>每行一项</span>
        </label>
        <Input.TextArea rows={4} placeholder={"鸡胸肉\n花生米\n胡萝卜"} value={ingredientsText} onChange={(e) => setIngredientsText(e.target.value)} />
      </div>

      <div style={{ marginBottom: 12 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 4, color: 'var(--text-secondary)' }}>
          烹饪步骤 <span style={{ fontWeight: 400, color: 'var(--text-tertiary)' }}>每行一步</span>
        </label>
        <Input.TextArea rows={6} placeholder={"鸡胸肉洗净切丁\n热锅下油炸花生米\n下鸡丁翻炒变色"} value={stepsText} onChange={(e) => setStepsText(e.target.value)} />
      </div>

      {error && <div style={{ fontSize: 13, color: 'var(--error)', marginBottom: 10 }}>{error}</div>}

      <Collapse
        ghost
        size="small"
        style={{ marginBottom: 16 }}
        items={[{
          key: 'advanced',
          label: '高级设置',
          children: (
            <div>
              <div style={{ marginBottom: 12 }}>
                <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 4 }}>模型</label>
                <Select
                  style={{ width: '100%' }}
                  value={modelName}
                  onChange={setModelName}
                  options={[
                    { label: 'qwen-max', value: 'qwen-max' },
                    { label: 'qwen-long', value: 'qwen-long' },
                    { label: 'qwen-plus', value: 'qwen-plus' },
                  ]}
                />
              </div>
              <div>
                <label style={{ fontSize: 13, fontWeight: 500 }}>
                  温度参数 <span style={{ fontWeight: 400, color: 'var(--text-tertiary)', marginLeft: 6 }}>{temperature}</span>
                </label>
                <Slider min={0} max={2} step={0.1} value={temperature} onChange={setTemperature} marks={{ 0: '0', 0.7: '0.7', 2: '2' }} />
              </div>
            </div>
          ),
        }]}
      />

      <Button type="primary" size="large" block loading={isLoading} onClick={handleProcess}>
        {isLoading ? '处理中…' : '开始处理'}
      </Button>
    </div>
  );
}
