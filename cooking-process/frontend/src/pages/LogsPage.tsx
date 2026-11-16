import { useState } from 'react';

const LOG_ITEMS = [
  { id: '#182431', time: '10:24', recipe: '宫保鸡丁', meta: '阶段 · 建模 · 运行中', status: 'run' },
  { id: '#181907', time: '09:19', recipe: '麻婆豆腐', meta: '完成 · 12:03', status: 'done' },
  { id: '#181544', time: '08:55', recipe: '糖醋里脊', meta: '完成 · 02:18', status: 'done' },
  { id: '#180230', time: '08:02', recipe: '水煮鱼片', meta: '等待中', status: 'wait' },
  { id: '#175011', time: '07:50', recipe: '东坡肉', meta: '失败 · 04:51', status: 'fail' },
  { id: '#174312', time: '07:43', recipe: '蒜蓉西兰花', meta: '完成 · 03:30', status: 'done' },
];

export default function LogsPage() {
  const [activeLog, setActiveLog] = useState(0);

  return (
    <>
      <div className="ds-page-hero">
        <div className="ds-ph-icon plain">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
          </svg>
        </div>
        <div>
          <div className="ds-ph-title">对话日志</div>
          <div className="ds-ph-sub">Conversation Logs · 检索历史菜谱处理对话与产物</div>
          <div className="ds-ph-tags">
            <span className="ds-ph-tag">共 1,284 条</span>
            <span className="ds-ph-tag">本周 +312</span>
          </div>
        </div>
        <div className="ds-ph-actions">
          <button className="ds-btn ds-btn-ghost">导出 CSV</button>
          <button className="ds-btn ds-btn-blue">筛选</button>
        </div>
      </div>

      <div className="ds-card" style={{ display: 'grid', gridTemplateColumns: '280px 1fr', minHeight: 720 }}>
        <div style={{ borderRight: '1px solid var(--slate-200)', overflow: 'auto' }}>
          <div style={{ padding: 14, borderBottom: '1px solid var(--slate-200)' }}>
            <input style={{ width: '100%', padding: '8px 12px', border: '1px solid var(--slate-200)', borderRadius: 6, fontSize: 12, outline: 'none', fontFamily: 'inherit' }} placeholder="搜索任务 ID / 菜谱…" />
          </div>
          {LOG_ITEMS.map((item, i) => (
            <div
              key={item.id}
              onClick={() => setActiveLog(i)}
              style={{
                padding: '12px 14px',
                borderBottom: '1px solid var(--slate-100)',
                cursor: 'pointer',
                background: activeLog === i ? 'var(--blue-50)' : undefined,
                borderLeft: activeLog === i ? '3px solid var(--blue)' : '3px solid transparent',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ fontSize: 11, fontFamily: 'JetBrains Mono, monospace', fontWeight: 600, color: 'var(--blue)' }}>{item.id}</span>
                <span style={{ fontSize: 10, color: 'var(--slate-400)', fontFamily: 'JetBrains Mono, monospace' }}>{item.time}</span>
              </div>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--navy-900)', marginTop: 4 }}>{item.recipe}</div>
              <div style={{ fontSize: 10, color: item.status === 'fail' ? 'var(--red)' : 'var(--slate-500)', marginTop: 2 }}>{item.meta}</div>
            </div>
          ))}
        </div>

        <div style={{ padding: '22px 26px', overflow: 'auto' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 18, paddingBottom: 16, borderBottom: '1px solid var(--slate-200)' }}>
            <div>
              <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--navy-900)' }}>宫保鸡丁 · 处理对话</div>
              <div style={{ fontFamily: 'JetBrains Mono, monospace', fontSize: 11, color: 'var(--slate-500)', marginTop: 4 }}>task_20260501_182431 · 操作员 张主厨</div>
            </div>
            <button className="ds-btn ds-btn-ghost">复制全文</button>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 20 }}>
            {[['输入字数', '128'], ['交互轮数', '6'], ['耗时 (累计)', '08:24'], ['Token 使用', '2,841']].map(([label, val]) => (
              <div key={label} style={{ background: 'var(--slate-50)', borderRadius: 8, padding: '12px 14px' }}>
                <div style={{ fontSize: 10, color: 'var(--slate-500)', textTransform: 'uppercase', letterSpacing: 1 }}>{label}</div>
                <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--navy-900)', marginTop: 4, fontFamily: 'JetBrains Mono, monospace' }}>{val}</div>
              </div>
            ))}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {[
              { role: 'user', name: '10:24:30 · 主厨', text: '请帮我把这份「宫保鸡丁」的菜谱处理为可执行流水线，最大并行度 3。' },
              { role: 'ai', name: '10:24:32 · culinary-llm-7b', text: '已识别 12 项食材、5 个步骤。检测到 <code>糖醋汁</code> 缺少配比，建议自动补全为 <code>2:1:0.5</code>（糖:醋:生抽）。是否继续？' },
              { role: 'user', name: '10:24:34 · 主厨', text: '同意补全，并将「炸花生米」前置到「腌制鸡肉」并行执行。' },
              { role: 'ai', name: '10:24:36 · culinary-llm-7b', text: '已重排 DAG。关键路径更新为 <code>00:12:30</code>，比原方案缩短 <b>1:45</b>。当前正在生成 Python 流水线代码…' },
            ].map((msg, i) => (
              <div key={i} style={{ display: 'flex', gap: 12 }}>
                <div style={{
                  width: 32, height: 32, borderRadius: '50%', flexShrink: 0, display: 'grid', placeItems: 'center',
                  fontSize: 11, fontWeight: 700, color: 'white',
                  background: msg.role === 'user' ? 'linear-gradient(135deg,#f97316,#ea580c)' : 'linear-gradient(135deg,#3b82f6,#8b5cf6)'
                }}>
                  {msg.role === 'user' ? '主' : 'AI'}
                </div>
                <div>
                  <div style={{ fontSize: 10, color: 'var(--slate-400)', fontFamily: 'JetBrains Mono, monospace', marginBottom: 4 }}>{msg.name}</div>
                  <div
                    style={{
                      background: msg.role === 'ai' ? 'var(--blue-50)' : 'var(--slate-50)',
                      borderRadius: 8, padding: '12px 14px', fontSize: 12, color: 'var(--navy-700)', lineHeight: 1.7, maxWidth: '80%'
                    }}
                    dangerouslySetInnerHTML={{ __html: msg.text }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}
