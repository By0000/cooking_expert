import { Tag } from 'antd';
import { PlayCircleOutlined, ArrowDownOutlined } from '@ant-design/icons';
import type { ExecutionBlock, ActionNode } from '../../types';

interface ScheduleVisualizerProps {
  blocks: ExecutionBlock[];
  actionNodes: ActionNode[];
}

export default function ScheduleVisualizer({ blocks, actionNodes }: ScheduleVisualizerProps) {
  const actionMap = new Map(actionNodes.map((n) => [n.id, n]));

  return (
    <div>
      <div className="panel-title" style={{ marginBottom: 12 }}>
        <PlayCircleOutlined /> 执行时间线
        <span style={{ marginLeft: 'auto', fontSize: 12, color: '#999' }}>
          {blocks.length} 个步骤
        </span>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        {blocks.map((block, idx) => {
          const isParallel = block.actions.length > 1;
          const isLast = idx === blocks.length - 1;

          return (
            <div key={block.block_id}>
              <div style={{
                display: 'flex',
                border: `2px solid ${isParallel ? '#1677ff' : '#d9d9d9'}`,
                borderRadius: 8,
                overflow: 'hidden',
              }}>
                <div style={{
                  width: 70,
                  minWidth: 70,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  background: isParallel
                    ? 'linear-gradient(135deg, #1677ff, #4096ff)'
                    : 'linear-gradient(135deg, #8c8c8c, #bfbfbf)',
                  color: 'white',
                  padding: '8px 4px',
                }}>
                  <div style={{ fontSize: 14, fontWeight: 700 }}>Step{block.block_id}</div>
                  {isParallel && (
                    <Tag color="blue" style={{ marginTop: 4, fontSize: 10 }}>
                      {block.actions.length}x
                    </Tag>
                  )}
                </div>

                <div style={{
                  flex: 1,
                  padding: '8px 12px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  flexWrap: 'wrap',
                  background: isParallel ? '#f0f5ff' : '#fafafa',
                }}>
                  {block.actions.map((actionId) => {
                    const action = actionMap.get(actionId);
                    if (!action) return null;
                    const reqEntries = Object.entries(action.req);
                    return (
                      <Tag
                        key={actionId}
                        color={isParallel ? 'blue' : 'default'}
                        style={{ margin: 2, fontSize: 12 }}
                        title={`ID: ${action.id}\n资源: ${reqEntries.map(([k, v]) => `${k}×${v}`).join(', ') || '无'}`}
                      >
                        {action.name}
                        {reqEntries.length > 0 && (
                          <span style={{ marginLeft: 4, opacity: 0.7, fontSize: 10 }}>
                            ({reqEntries.slice(0, 2).map(([k, v]) => `${k}×${v}`).join(', ')})
                          </span>
                        )}
                      </Tag>
                    );
                  })}
                </div>
              </div>

              {!isLast && (
                <div style={{ textAlign: 'center', padding: '4px 0', color: '#bbb', fontSize: 12 }}>
                  <ArrowDownOutlined />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
