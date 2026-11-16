import { useState } from 'react';
import { message } from 'antd';
import DagJsonInput from './DagJsonInput';
import ScheduleVisualizer from './ScheduleVisualizer';
import SequenceViewer from './SequenceViewer';
import StatsPanel from './StatsPanel';
import { d2iRunFullPipeline } from '../../services/api';
import type { PipelineResult, Constraints } from '../../types';

export default function InstructionPage() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PipelineResult | null>(null);

  const handleRun = async (rawDag: any, constraints: Constraints) => {
    setLoading(true);
    setResult(null);
    try {
      const res = await d2iRunFullPipeline(rawDag, constraints);
      if (res.success) {
        setResult(res.data);
        message.success('指令生成完成');
      } else {
        message.error(res.message || '指令生成失败');
      }
    } catch (err: any) {
      message.error('请求失败: ' + (err.message || '未知错误'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', gap: 24, minHeight: 'calc(100vh - 120px)' }}>
      <div style={{ width: 420, minWidth: 420 }}>
        <div className="panel" style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
          <div className="panel-title">⚙️ 参数配置</div>
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
            <DagJsonInput onRun={handleRun} loading={loading} />
          </div>
        </div>
      </div>

      <div style={{ flex: 1, overflow: 'auto' }}>
        {!result ? (
          <div className="panel" style={{ height: '100%' }}>
            <div className="empty-state" style={{ minHeight: 300 }}>
              <div style={{ fontSize: 40, marginBottom: 12, opacity: 0.3 }}>📋</div>
              <div>在左侧输入 DAG 数据并点击「运行流水线」</div>
              <div style={{ fontSize: 13, color: '#999', marginTop: 4 }}>
                系统将完成预处理、调度和指令生成三步操作
              </div>
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div className="panel">
              <StatsPanel
                preprocessStats={result.preprocess_stats}
                scheduleStats={result.schedule_stats}
                constraints={result.constraints}
              />
            </div>
            <div className="panel">
              <ScheduleVisualizer
                blocks={result.schedule_exec.execution_plan.blocks}
                actionNodes={result.sched_dag.action_nodes}
              />
            </div>
            <div className="panel">
              <SequenceViewer sequenceText={result.sequence_text} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
