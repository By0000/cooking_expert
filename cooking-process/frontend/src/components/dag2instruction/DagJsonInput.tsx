import { useState, useRef } from 'react';
import { Button, InputNumber, Input, message } from 'antd';
import { UploadOutlined, PlayCircleOutlined } from '@ant-design/icons';

interface DagJsonInputProps {
  onRun: (rawDag: any, constraints: { M: number; K: Record<string, number> }) => void;
  loading: boolean;
}

const SAMPLE_RAW_DAG = {
  "schema_version": "raw_dag_v1",
  "recipe_id": 0,
  "recipe_name": "清炒青菜",
  "original_recipe": {
    "id": 0,
    "name": "清炒青菜",
    "recipeIngredient": ["300g小青菜", "15ml食用油", "3g盐", "2瓣蒜"],
    "recipeInstructions": [
      "青菜洗净，蒜切片",
      "锅加热至180℃，加入15ml食用油",
      "油加热30秒后，放入蒜片翻炒10秒",
      "加入青菜翻炒60秒",
      "加入3g盐，翻炒15秒，出锅"
    ]
  },
  "entities": [
    { "id": 0, "type": "Food", "text": "小青菜", "step": 0 },
    { "id": 1, "type": "Quant", "text": "300g", "step": 0 },
    { "id": 2, "type": "Cond", "text": "食用油", "step": 0 },
    { "id": 3, "type": "Quant", "text": "15ml", "step": 0 },
    { "id": 4, "type": "Cond", "text": "盐", "step": 0 },
    { "id": 5, "type": "Quant", "text": "3g", "step": 0 },
    { "id": 6, "type": "Food", "text": "蒜", "step": 0 },
    { "id": 7, "type": "Quant", "text": "2瓣", "step": 0 },
    { "id": 8, "type": "ChefAct", "text": "洗净", "step": 1 },
    { "id": 9, "type": "State", "text": "洗净的青菜", "step": 1 },
    { "id": 10, "type": "Container", "text": "盆", "step": 1 },
    { "id": 11, "type": "ChefAct", "text": "切片", "step": 1 },
    { "id": 12, "type": "State", "text": "切片的蒜", "step": 1 },
    { "id": 13, "type": "Tool", "text": "刀", "step": 1 },
    { "id": 14, "type": "Container", "text": "砧板", "step": 1 },
    { "id": 15, "type": "Container", "text": "锅", "step": 2 },
    { "id": 16, "type": "Temp", "text": "180℃", "step": 2 },
    { "id": 17, "type": "ChefAct", "text": "加热", "step": 2 },
    { "id": 18, "type": "ChefAct", "text": "加入", "step": 2 },
    { "id": 19, "type": "Dur", "text": "30秒", "step": 3 },
    { "id": 20, "type": "ChefAct", "text": "放入", "step": 3 },
    { "id": 21, "type": "ChefAct", "text": "翻炒", "step": 3 },
    { "id": 22, "type": "Dur", "text": "10秒", "step": 3 },
    { "id": 23, "type": "ChefAct", "text": "加入", "step": 4 },
    { "id": 24, "type": "ChefAct", "text": "翻炒", "step": 4 },
    { "id": 25, "type": "Dur", "text": "60秒", "step": 4 },
    { "id": 26, "type": "ChefAct", "text": "加入", "step": 5 },
    { "id": 27, "type": "ChefAct", "text": "翻炒", "step": 5 },
    { "id": 28, "type": "Dur", "text": "15秒", "step": 5 },
    { "id": 29, "type": "ChefAct", "text": "出锅", "step": 5 },
    { "id": 30, "type": "Tool", "text": "铲子", "step": 3 }
  ],
  "relationships": [
    { "from": 1, "to": 0, "type": "Attr", "step": 0 },
    { "from": 3, "to": 2, "type": "Attr", "step": 0 },
    { "from": 5, "to": 4, "type": "Attr", "step": 0 },
    { "from": 7, "to": 6, "type": "Attr", "step": 0 },
    { "from": 0, "to": 8, "type": "Handle", "step": 1 },
    { "from": 8, "to": 9, "type": "Gen", "step": 1 },
    { "from": 10, "to": 8, "type": "Use", "step": 1 },
    { "from": 6, "to": 11, "type": "Handle", "step": 1 },
    { "from": 11, "to": 12, "type": "Gen", "step": 1 },
    { "from": 13, "to": 11, "type": "Use", "step": 1 },
    { "from": 14, "to": 11, "type": "Use", "step": 1 },
    { "from": 15, "to": 17, "type": "Use", "step": 2 },
    { "from": 16, "to": 17, "type": "Cond", "step": 2 },
    { "from": 17, "to": 18, "type": "Seq", "step": 2 },
    { "from": 2, "to": 18, "type": "Handle", "step": 2 },
    { "from": 19, "to": 17, "type": "Attr", "step": 3 },
    { "from": 18, "to": 20, "type": "Seq", "step": 3 },
    { "from": 12, "to": 20, "type": "Handle", "step": 3 },
    { "from": 20, "to": 21, "type": "Seq", "step": 3 },
    { "from": 30, "to": 21, "type": "Use", "step": 3 },
    { "from": 22, "to": 21, "type": "Cond", "step": 3 },
    { "from": 21, "to": 23, "type": "Seq", "step": 4 },
    { "from": 9, "to": 23, "type": "Handle", "step": 4 },
    { "from": 23, "to": 24, "type": "Seq", "step": 4 },
    { "from": 25, "to": 24, "type": "Cond", "step": 4 },
    { "from": 24, "to": 26, "type": "Seq", "step": 5 },
    { "from": 4, "to": 26, "type": "Handle", "step": 5 },
    { "from": 26, "to": 27, "type": "Seq", "step": 5 },
    { "from": 28, "to": 27, "type": "Cond", "step": 5 },
    { "from": 27, "to": 29, "type": "Seq", "step": 5 }
  ]
};

export default function DagJsonInput({ onRun, loading }: DagJsonInputProps) {
  const [jsonInput, setJsonInput] = useState('');
  const [M, setM] = useState(3);
  const [K, setK] = useState('{"锅": 1, "铲子": 1, "刀": 1, "砧板": 1, "盆": 1}');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (event) => {
          setJsonInput(event.target?.result as string || '');
      };
      reader.readAsText(file);
    }
  };

  const handleRun = () => {
    try {
      const rawDag = JSON.parse(jsonInput);
      const kParsed = JSON.parse(K);
      onRun(rawDag, { M, K: kParsed });
    } catch (err: any) {
      message.error('JSON 格式错误: ' + err.message);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
        <Button
          icon={<UploadOutlined />}
          onClick={() => fileInputRef.current?.click()}
          style={{ flex: 1 }}
        >
          选择文件
        </Button>
        <Button type="dashed" onClick={() => setJsonInput(JSON.stringify(SAMPLE_RAW_DAG, null, 2))}>
          加载示例
        </Button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".json"
          onChange={handleFileChange}
          style={{ display: 'none' }}
        />
      </div>

      <div className="code-editor-wrap" style={{ flex: 1, marginBottom: 8, display: 'flex', flexDirection: 'column' }}>
        <div className="code-editor-header">
          <span className="dot red"></span>
          <span className="dot yellow"></span>
          <span className="dot green"></span>
          <span className="filename">raw_dag.json</span>
        </div>
        <textarea
          className="code-editor-area"
          value={jsonInput}
          onChange={(e) => setJsonInput(e.target.value)}
          placeholder={'{\n  "schema_version": "raw_dag_v1",\n  ...'}
          style={{ flex: 1, minHeight: 300 }}
        />
      </div>

      <div style={{ padding: 12, background: '#fafafa', borderRadius: 8, border: '1px solid #eee', marginBottom: 8 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
          <label style={{ fontSize: 13, fontWeight: 500, minWidth: 80 }}>执行机构 (M)</label>
          <InputNumber min={1} max={10} value={M} onChange={(v) => setM(v || 3)} style={{ width: 60 }} />
          <span style={{ fontSize: 12, color: '#999' }}>1-10</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <label style={{ fontSize: 13, fontWeight: 500, minWidth: 80 }}>工具约束 (K)</label>
          <Input
            value={K}
            onChange={(e) => setK(e.target.value)}
            placeholder='{"锅": 1, ...}'
            style={{ flex: 1, fontFamily: 'monospace', fontSize: 12 }}
          />
        </div>
      </div>

      <Button
        type="primary"
        size="large"
        block
        icon={<PlayCircleOutlined />}
        loading={loading}
        disabled={!jsonInput.trim()}
        onClick={handleRun}
      >
        {loading ? '运行中...' : '运行流水线'}
      </Button>
    </div>
  );
}
