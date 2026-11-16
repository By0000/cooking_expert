import { RightOutlined } from '@ant-design/icons';
import {
  EditOutlined,
  ApartmentOutlined,
  CodeOutlined,
  RocketOutlined,
} from '@ant-design/icons';
import type { PageMode } from '../types';

interface ModeSelectorProps {
  onSelect: (mode: PageMode) => void;
}

const modes = [
  {
    key: 'recipe-refine' as PageMode,
    title: '菜谱精细化',
    desc: '将粗糙的菜谱通过 AI 模型精细化处理，补全食材形状、烹饪温度、时间和调味用量等细节信息。',
    icon: <EditOutlined />,
    color: 'blue' as const,
    flow: '粗糙菜谱 → 精细化菜谱',
  },
  {
    key: 'dag-generate' as PageMode,
    title: 'DAG 图生成',
    desc: '解析菜谱文本，提取实体与关系，构建烹饪流程的有向无环图（DAG）可视化。',
    icon: <ApartmentOutlined />,
    color: 'green' as const,
    flow: '菜谱文本 → DAG 图',
  },
  {
    key: 'instruction-generate' as PageMode,
    title: '执行指令生成',
    desc: '基于 DAG 数据进行调度优化，生成可执行函数指令序列，支持资源约束和并行执行。',
    icon: <CodeOutlined />,
    color: 'orange' as const,
    flow: 'DAG 数据 → 执行指令',
  },
  {
    key: 'full-pipeline' as PageMode,
    title: '全流程处理',
    desc: '一键完成三阶段处理：从粗糙菜谱到精细化菜谱，生成 DAG 图，最终输出可执行指令。',
    icon: <RocketOutlined />,
    color: 'purple' as const,
    flow: '粗糙菜谱 → 精细化 → DAG → 指令',
  },
];

export default function ModeSelector({ onSelect }: ModeSelectorProps) {
  return (
    <div>
      <div style={{ textAlign: 'center', margin: '20px 0 10px', color: 'var(--text-secondary)', fontSize: 14 }}>
        请选择处理模式
      </div>

      <div className="mode-grid">
        {modes.map((mode) => (
          <div
            key={mode.key}
            className="mode-card"
            onClick={() => onSelect(mode.key)}
          >
            <div className={`card-icon ${mode.color}`}>
              {mode.icon}
            </div>
            <h3>{mode.title}</h3>
            <p className="card-desc">{mode.desc}</p>
            <div className="card-flow">
              <span>{mode.flow}</span>
              <RightOutlined style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--primary)' }} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
