import { useState } from 'react';
import { Button, Statistic } from 'antd';
import { CopyOutlined, CheckOutlined, CodeOutlined } from '@ant-design/icons';

interface SequenceViewerProps {
  sequenceText: string;
}

export default function SequenceViewer({ sequenceText }: SequenceViewerProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(sequenceText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch { /* ignore */ }
  };

  const lineCount = sequenceText.split('\n').length;

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <div className="panel-title" style={{ marginBottom: 0 }}>
          <CodeOutlined /> 函数指令序列
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Statistic value={lineCount} suffix="行" valueStyle={{ fontSize: 13 }} />
          <Button
            size="small"
            type={copied ? 'primary' : 'default'}
            icon={copied ? <CheckOutlined /> : <CopyOutlined />}
            onClick={handleCopy}
          >
            {copied ? '已复制' : '复制'}
          </Button>
        </div>
      </div>

      <div className="code-editor-wrap">
        <div className="code-editor-header">
          <span className="dot red"></span>
          <span className="dot yellow"></span>
          <span className="dot green"></span>
          <span className="filename">pipeline.py</span>
        </div>
        <pre
          style={{
            padding: 12,
            margin: 0,
            color: '#cdd6f4',
            fontSize: 13,
            lineHeight: 1.6,
            overflowX: 'auto',
            fontFamily: '"JetBrains Mono", "Fira Code", Monaco, Menlo, monospace',
            whiteSpace: 'pre-wrap',
            wordBreak: 'break-word',
            background: '#1e1e2e',
          }}
        >
          <code>{sequenceText}</code>
        </pre>
        <div style={{
          padding: '4px 12px',
          background: '#181825',
          borderTop: '1px solid #313244',
          display: 'flex',
          justifyContent: 'space-between',
          fontSize: 11,
          color: '#666',
        }}>
          <span>{lineCount} 行</span>
          <span>Python</span>
        </div>
      </div>
    </div>
  );
}
