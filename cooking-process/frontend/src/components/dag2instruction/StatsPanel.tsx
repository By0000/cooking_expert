import { Tag } from 'antd';
import { BarChartOutlined } from '@ant-design/icons';
import type { PreprocessStats, ScheduleStats, Constraints } from '../../types';

interface StatsPanelProps {
  preprocessStats: PreprocessStats;
  scheduleStats: ScheduleStats;
  constraints: Constraints;
}

export default function StatsPanel({ preprocessStats, scheduleStats, constraints }: StatsPanelProps) {
  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <div className="panel-title" style={{ marginBottom: 0 }}>
          <BarChartOutlined /> 统计概览
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          <Tag>M={constraints.M}</Tag>
          <Tag color="blue">K={Object.keys(constraints.K).length} 项</Tag>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
        <div style={{ padding: 12, background: '#f6ffed', borderRadius: 8, border: '1px solid #b7eb8f', textAlign: 'center' }}>
          <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>动作</div>
          <div style={{ fontSize: 22, fontWeight: 700, color: '#52c41a' }}>{preprocessStats.action_count}</div>
        </div>
        <div style={{ padding: 12, background: '#f6ffed', borderRadius: 8, border: '1px solid #b7eb8f', textAlign: 'center' }}>
          <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>依赖</div>
          <div style={{ fontSize: 22, fontWeight: 700, color: '#52c41a' }}>{preprocessStats.dep_count}</div>
        </div>
        <div style={{ padding: 12, background: '#e6f4ff', borderRadius: 8, border: '1px solid #91caff', textAlign: 'center' }}>
          <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>Block</div>
          <div style={{ fontSize: 22, fontWeight: 700, color: '#1677ff' }}>{scheduleStats.total_blocks}</div>
        </div>
        <div style={{ padding: 12, background: '#e6f4ff', borderRadius: 8, border: '1px solid #91caff', textAlign: 'center' }}>
          <div style={{ fontSize: 12, color: '#666', marginBottom: 4 }}>最大并行</div>
          <div style={{ fontSize: 22, fontWeight: 700, color: '#1677ff' }}>{scheduleStats.max_parallelism}</div>
        </div>
      </div>

      {scheduleStats.actions_per_block.length > 0 && (
        <div style={{ marginTop: 12, padding: 12, background: '#fafafa', borderRadius: 8, border: '1px solid #eee' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: '#666', marginBottom: 8 }}>
            <span>Block 动作分布</span>
            <span>
              {scheduleStats.actions_per_block.filter((c) => c > 1).length} 并行 / {' '}
              {scheduleStats.actions_per_block.filter((c) => c === 1).length} 串行
            </span>
          </div>
          <div style={{ display: 'flex', gap: 2, height: 20 }}>
            {scheduleStats.actions_per_block.map((count, index) => (
              <div
                key={index}
                title={`Block ${index + 1}: ${count} 动作`}
                style={{
                  flex: 1,
                  background: count > 1 ? '#1677ff' : '#d9d9d9',
                  borderRadius: 2,
                  position: 'relative',
                  cursor: 'pointer',
                  transition: 'opacity 0.2s',
                }}
                onMouseEnter={(e) => { e.currentTarget.style.opacity = '0.8'; }}
                onMouseLeave={(e) => { e.currentTarget.style.opacity = '1'; }}
              >
                {count > 1 && (
                  <span style={{
                    position: 'absolute', inset: 0,
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    fontSize: 10, fontWeight: 600, color: 'white',
                  }}>{count}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
