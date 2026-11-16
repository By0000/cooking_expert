import { useState } from 'react';
import { Button, Input } from 'antd';
import { EXAMPLE_RECIPE_TEXTS } from '../../services/examples';

interface RecipeTextInputProps {
  onSubmit: (text: string) => void;
  isProcessing: boolean;
}

export default function RecipeTextInput({ onSubmit, isProcessing }: RecipeTextInputProps) {
  const [text, setText] = useState('');

  const handleLoadExample = (exampleText: string) => {
    setText(exampleText);
  };

  return (
    <div>
      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        {EXAMPLE_RECIPE_TEXTS.map((ex) => (
          <Button key={ex.name} size="small" onClick={() => handleLoadExample(ex.text)} disabled={isProcessing}>
            {ex.name}
          </Button>
        ))}
      </div>

      <Input.TextArea
        rows={12}
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={'请输入菜谱文本，例如：\n1. 番茄切块，鸡蛋打散\n2. 热锅倒油，倒入蛋液\n3. 炒至蛋液凝固，盛出'}
        disabled={isProcessing}
        style={{ fontFamily: 'inherit', marginBottom: 12 }}
      />

      <Button
        type="primary"
        size="large"
        block
        loading={isProcessing}
        disabled={!text.trim()}
        onClick={() => onSubmit(text)}
      >
        {isProcessing ? '处理中...' : '生成 DAG 图'}
      </Button>

      <div style={{ marginTop: 12, padding: '10px 12px', background: '#f0f5ff', borderRadius: 8, border: '1px solid #d6e4ff', fontSize: 13, color: '#666' }}>
        💡 热门提示： 系统会自动提取菜谱中的实体（食材、工具、状态等）和关系，构建烹饪流程的有向无环图。
      </div>
    </div>
  );
}
