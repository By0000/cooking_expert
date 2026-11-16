import { useEffect, useRef } from 'react';
import type { PageMode } from '../types';

interface DashboardPageProps {
  onNavigate: (page: PageMode) => void;
}

function KpiCard({ icon, label, value, delta, deltaType, color }: {
  icon: string; label: string; value: string; delta: string; deltaType: 'up' | 'down'; color: string;
}) {
  const valRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = valRef.current;
    if (!el) return;
    const txt = value;
    const num = parseFloat(txt.replace(/[^0-9.]/g, ''));
    if (isNaN(num)) return;
    const suffix = txt.replace(/[\d,.]/g, '');
    const start = num * 0.6;
    const dur = 800;
    const t0 = performance.now();
    function step(now: number) {
      const k = Math.min(1, (now - t0) / dur);
      const v = start + (num - start) * (1 - Math.pow(1 - k, 3));
      if (el) el.textContent = (Number.isInteger(num) ? Math.round(v).toLocaleString() : v.toFixed(1)) + suffix;
      if (k < 1) requestAnimationFrame(step);
      else if (el) el.textContent = txt;
    }
    requestAnimationFrame(step);
  }, [value]);

  return (
    <div className="ds-kpi">
      <div className={`ds-kpi-icon ${color}`} dangerouslySetInnerHTML={{ __html: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">${icon}</svg>` }} />
      <div className="ds-kpi-label">{label}</div>
      <div className="ds-kpi-value ds-mono" ref={valRef}>{value}</div>
      <div className={`ds-kpi-delta ${deltaType}`}>{deltaType === 'up' ? '▲' : '▼'} {delta}</div>
    </div>
  );
}

const MODULES: { key: PageMode; color: string; num: string; title: string; desc: string; cta: string; icon: string }[] = [
  {
    key: 'workbench', color: 'blue', num: 'MODULE / 01', title: '菜谱精细化引擎',
    desc: '将非结构化菜谱文本\n解析为结构化数据', cta: '进入工作台 →',
    icon: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="9" y1="13" x2="15" y2="13"/><line x1="9" y1="17" x2="15" y2="17"/>',
  },
  {
    key: 'dag', color: 'green', num: 'MODULE / 02', title: '工艺 DAG 建模',
    desc: '生成工艺流程\n有向无环依赖图', cta: '进入图谱 →',
    icon: '<circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><line x1="8" y1="8" x2="11" y2="15"/><line x1="16" y1="8" x2="13" y2="15"/>',
  },
  {
    key: 'lab', color: 'orange', num: 'MODULE / 03', title: '指令代码生成器',
    desc: '转化为 Python\n可执行代码与约束', cta: '进入实验室 →',
    icon: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
  },
  {
    key: 'pipeline', color: 'purple', num: 'MODULE / 04', title: '全自动流水线',
    desc: '端到端一键处理\n实时监控与产物', cta: '进入监控 →',
    icon: '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
  },
];

export default function DashboardPage({ onNavigate }: DashboardPageProps) {
  return (
    <>
      <section className="ds-welcome-row">
        <div className="ds-welcome">
          <h2>欢迎回来，主厨 <span style={{ fontSize: 18 }}>👨‍🍳</span></h2>
          <p>烹饪工艺数字化系统 · 运行概览</p>
          <div className="ds-welcome-meta"><span>当前轮值 · <b>白班</b></span><span>·</span><span>本周完成 · <b>1,284</b></span></div>
        </div>
        <KpiCard color="blue" label="今日处理菜谱" value="128" delta="23.5% 较昨日" deltaType="up" icon='<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>' />
        <KpiCard color="green" label="生成指令数" value="3,562" delta="14.7% 本周" deltaType="up" icon='<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>' />
        <KpiCard color="purple" label="DAG 节点总数" value="8,914" delta="5.2% 较昨日" deltaType="up" icon='<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>' />
        <KpiCard color="amber" label="运行中任务" value="24" delta="3.2% 较昨日" deltaType="down" icon='<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>' />
        <KpiCard color="orange" label="成功率" value="98.6%" delta="2.3% 较上周" deltaType="up" icon='<polyline points="20 6 9 17 4 12"/>' />
      </section>

      <section>
        <div className="ds-sec-head">
          <div className="ds-sec-num">★</div>
          <div className="ds-sec-title">核心功能模块</div>
          <span className="ds-sec-sub">点击进入对应工作台</span>
        </div>
        <div className="ds-modules">
          {MODULES.map(m => (
            <div key={m.key} className={`ds-module ${m.color}`} onClick={() => onNavigate(m.key)}>
              <div className="ds-m-icon" dangerouslySetInnerHTML={{ __html: `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${m.icon}</svg>` }} />
              <div className="ds-m-num">{m.num}</div>
              <div className="ds-m-title">{m.title}</div>
              <div className="ds-m-desc">{m.desc.split('\n').map((l, i) => <span key={i}>{l}{i === 0 && <br />}</span>)}</div>
              <div className="ds-m-cta">{m.cta}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="ds-bottom-grid">
        <div className="ds-card">
          <div className="ds-card-head">
            <h3>近期任务</h3>
            <div className="ds-ch-actions"><button className="ds-btn ds-btn-ghost ds-btn-sm">查看全部</button></div>
          </div>
          <table className="ds-recent-table">
            <thead>
              <tr><th>任务 ID</th><th>菜谱</th><th>阶段</th><th>状态</th><th>耗时</th></tr>
            </thead>
            <tbody>
              <tr><td className="ds-task-id ds-mono">task_20260501_182431</td><td>宫保鸡丁</td><td>建模 (Model)</td><td><span className="ds-status-tag run">● 运行中</span></td><td className="ds-mono">08:24</td></tr>
              <tr><td className="ds-task-id ds-mono">task_20260501_181907</td><td>麻婆豆腐</td><td>生成 (Generate)</td><td><span className="ds-status-tag done">✓ 完成</span></td><td className="ds-mono">12:03</td></tr>
              <tr><td className="ds-task-id ds-mono">task_20260501_181544</td><td>糖醋里脊</td><td>解析 (Parse)</td><td><span className="ds-status-tag done">✓ 完成</span></td><td className="ds-mono">02:18</td></tr>
              <tr><td className="ds-task-id ds-mono">task_20260501_180230</td><td>水煮鱼片</td><td>建模 (Model)</td><td><span className="ds-status-tag wait">⋯ 等待中</span></td><td className="ds-mono">—</td></tr>
              <tr><td className="ds-task-id ds-mono">task_20260501_175011</td><td>东坡肉</td><td>生成 (Generate)</td><td><span className="ds-status-tag fail">✕ 失败</span></td><td className="ds-mono">04:51</td></tr>
            </tbody>
          </table>
        </div>
        <div className="ds-card">
          <div className="ds-card-head"><h3>执行队列</h3><div className="ds-ch-actions"><button className="ds-btn ds-btn-ghost ds-btn-sm">优先级</button></div></div>
          {[
            { name: '鱼香肉丝', sub: '优先级 P0 · 客户 VIP', eta: '~ 06:24', priority: 'high' },
            { name: '回锅肉', sub: '优先级 P1 · 标准', eta: '~ 11:08', priority: 'med' },
            { name: '蒜蓉西兰花', sub: '优先级 P1 · 标准', eta: '~ 03:30', priority: 'med' },
            { name: '紫菜蛋花汤', sub: '优先级 P2 · 批处理', eta: '~ 02:00', priority: 'low' },
          ].map(q => (
            <div key={q.name} className="ds-queue-item">
              <div className={`ds-q-priority ${q.priority}`}></div>
              <div className="ds-q-meta">
                <div className="ds-q-name">{q.name}</div>
                <div className="ds-q-sub ds-mono">{q.sub}</div>
              </div>
              <div className="ds-q-eta ds-mono">{q.eta}</div>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
