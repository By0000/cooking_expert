import { ArrowRight, Bot, FileCog, PlayCircle, Utensils } from 'lucide-react';
import type { PageKey } from '../types/cooking';

const workflow = [
  { label: '选择菜谱', detail: '从菜谱流程开始', page: 'recipes', icon: Utensils },
  { label: '视频与复刻', detail: '关联视频并保存精细化结果', page: 'replication', icon: PlayCircle },
  { label: '工艺准备', detail: '生成菜谱工艺文件', page: 'processFiles', icon: FileCog },
  { label: '执行中心', detail: '创建执行任务', page: 'execution', icon: Bot },
] as const;

export function WorkflowNav({ page, go }: { page: PageKey; go: (page: PageKey) => void }) {
  const current = page;
  return <nav className="business-workflow" aria-label="烹饪业务流程">
    {workflow.map(({ label, detail, page: target, icon: Icon }, index) => <div className="business-workflow-item" key={target}>
      <button className={current === target ? 'active' : ''} onClick={() => go(target)} aria-current={current === target ? 'step' : undefined}>
        <span className="business-workflow-icon"><Icon size={18} /></span>
        <span><strong>{label}</strong><small>{detail}</small></span><b>{String(index + 1).padStart(2, '0')}</b>
      </button>
      {index < workflow.length - 1 && <ArrowRight className="business-workflow-arrow" size={16} aria-hidden="true" />}
    </div>)}
  </nav>;
}
