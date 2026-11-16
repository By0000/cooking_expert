import { Bot, Clock3, PlayCircle } from 'lucide-react';
import type { ExecutionTask } from '../../models/task';
import { taskStatusLabels } from '../../services/executionTaskStore';

export function TaskLogCard({ tasks, totalCount }: { tasks: ExecutionTask[]; totalCount: number }) {
  return <section className="home-task-log" aria-label="任务日志">
    <header><div><span className="home-task-log-kicker">EXECUTION / LIVE RECORD</span><h2>任务日志</h2></div><span className="home-task-log-count">最近 {tasks.length} 条</span></header>
    {tasks.length ? <div className="home-task-log-list">{tasks.map(task => <article className="home-task-log-row" key={task.id}>
      <div className="home-task-log-main"><span className="home-task-log-icon"><PlayCircle size={16} /></span><strong>{task.recipeName}</strong><em className={`home-task-status ${task.status}`}>{taskStatusLabels[task.status]}</em></div>
      <div className="home-task-log-meta"><span><Bot size={13} />{task.deviceName}</span><span><Clock3 size={13} />{new Date(task.updatedAt).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false })}</span><span>{task.completedSteps}/{task.steps.length} 步</span></div>
    </article>)}</div> : <div className="home-task-log-empty"><PlayCircle size={23} /><strong>暂无执行记录</strong><span>创建执行任务后，动态会显示在这里。</span></div>}
    <footer>共 {totalCount} 条任务记录 <span>LOCAL TASK STREAM</span></footer>
  </section>;
}
