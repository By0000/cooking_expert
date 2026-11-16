import { useState } from 'react';

const FAQ_ITEMS = [
  {
    q: '如何调整最大并行度？',
    a: '在「指令生成实验室 → 约束配置」中修改 max_parallelism，保存后会重新计算关键路径与甘特图。请确保该值不超过实际可用的炉具与机械臂数量。',
    open: true,
  },
  { q: 'DAG 中出现循环依赖怎么办？', a: '', open: false },
  { q: '支持哪些菜谱文本格式？', a: '', open: false },
  { q: '如何回滚到上一版流水线代码？', a: '', open: false },
  { q: 'API Key 多久轮换一次？', a: '', open: false },
];

export default function HelpPage() {
  const [openFaq, setOpenFaq] = useState(0);

  return (
    <>
      <div style={{
        background: 'linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%)',
        color: 'white', borderRadius: 12, padding: '36px 40px',
        position: 'relative', overflow: 'hidden', marginBottom: 16,
      }}>
        <div style={{ position: 'absolute', right: -40, top: -40, width: 220, height: 220, background: 'radial-gradient(closest-side, rgba(249,115,22,0.4), transparent)', pointerEvents: 'none' }} />
        <h2 style={{ margin: 0, fontSize: 28, fontWeight: 800 }}>👨‍🍳 帮助中心</h2>
        <p style={{ marginTop: 6, color: '#cbd5e1', fontSize: 13 }}>查找文档、常见问题、API 参考与联系入口</p>
        <div style={{ marginTop: 18, maxWidth: 520, background: 'white', borderRadius: 8, padding: '12px 16px', display: 'flex', alignItems: 'center', gap: 10 }}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" strokeWidth="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <input placeholder='试试搜索 "DAG"、 "并行度"、 "API 凭据"…' style={{ flex: 1, border: 'none', outline: 'none', fontSize: 13, fontFamily: 'inherit' }} />
          <span style={{ fontSize: 10, padding: '2px 6px', background: 'var(--slate-100)', borderRadius: 4, color: 'var(--slate-500)', fontFamily: 'JetBrains Mono, monospace' }}>⌘ K</span>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginBottom: 16 }}>
        {[
          { color: 'var(--blue-50)', textColor: 'var(--blue)', title: '快速入门', desc: '从导入第一份菜谱到生成可执行流水线，5 分钟掌握主流程。', meta: '12 篇 · 更新 2026-04-28', icon: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>' },
          { color: 'var(--green-50)', textColor: 'var(--green)', title: 'DAG 建模指南', desc: '理解节点类型、关键路径分析以及如何手工修正循环依赖。', meta: '8 篇 · 更新 2026-04-22', icon: '<circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><line x1="8" y1="8" x2="11" y2="15"/><line x1="16" y1="8" x2="13" y2="15"/>' },
          { color: 'var(--orange-50)', textColor: 'var(--orange)', title: 'API 参考', desc: 'REST / WebSocket 接口与示例代码（Python · TypeScript · cURL）。', meta: 'REST v2.1 · WS v1.4', icon: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>' },
        ].map(card => (
          <div key={card.title} style={{ background: 'white', border: '1px solid var(--slate-200)', borderRadius: 10, padding: '18px 20px', cursor: 'pointer', transition: 'border-color .15s, box-shadow .15s' }}
            onMouseEnter={e => { (e.currentTarget as HTMLElement).style.borderColor = 'var(--blue)'; (e.currentTarget as HTMLElement).style.boxShadow = '0 6px 20px -8px rgba(59,130,246,0.2)'; }}
            onMouseLeave={e => { (e.currentTarget as HTMLElement).style.borderColor = 'var(--slate-200)'; (e.currentTarget as HTMLElement).style.boxShadow = 'none'; }}
          >
            <div style={{ width: 36, height: 36, borderRadius: 8, background: card.color, color: card.textColor, display: 'grid', placeItems: 'center', marginBottom: 12 }}
              dangerouslySetInnerHTML={{ __html: `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">${card.icon}</svg>` }}
            />
            <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--navy-900)' }}>{card.title}</div>
            <div style={{ fontSize: 11, color: 'var(--slate-500)', marginTop: 4, lineHeight: 1.6 }}>{card.desc}</div>
            <div style={{ fontSize: 10, color: 'var(--slate-400)', marginTop: 10, fontFamily: 'JetBrains Mono, monospace' }}>{card.meta}</div>
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 16 }}>
        <div className="ds-card" style={{ padding: '20px 24px' }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--navy-900)', marginBottom: 10 }}>常见问题</div>
          {FAQ_ITEMS.map((item, i) => (
            <div key={i} style={{ borderBottom: i < FAQ_ITEMS.length - 1 ? '1px solid var(--slate-100)' : 'none', padding: '12px 0' }}>
              <div
                onClick={() => setOpenFaq(openFaq === i ? -1 : i)}
                style={{ fontSize: 12, fontWeight: 600, color: 'var(--navy-900)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', cursor: 'pointer' }}
              >
                {item.q}
                <span style={{ color: 'var(--slate-400)', fontWeight: 400, fontSize: 16 }}>{openFaq === i ? '−' : '＋'}</span>
              </div>
              {openFaq === i && item.a && (
                <div style={{ fontSize: 12, color: 'var(--slate-600)', marginTop: 8, lineHeight: 1.7 }}
                  dangerouslySetInnerHTML={{ __html: item.a.replace(/max_parallelism/g, '<code style="background:rgba(0,0,0,0.04);padding:1px 5px;border-radius:3px;font-family:JetBrains Mono,monospace;font-size:11px;color:var(--orange)">max_parallelism</code>') }}
                />
              )}
            </div>
          ))}
        </div>

        <div className="ds-card" style={{ padding: '20px 24px' }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--navy-900)', marginBottom: 10 }}>联系我们</div>
          {[
            { title: '技术支持邮箱', sub: 'support@culinary-os.io', icon: '<path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/>' },
            { title: '7×24 值班', sub: '+86 400-888-CHEF', icon: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.37 1.9.72 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.35 1.85.59 2.81.72A2 2 0 0 1 22 16.92z"/>' },
            { title: '在线客服', sub: '工作日 09:00 - 21:00', icon: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>' },
          ].map(row => (
            <div key={row.title} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '12px 0', borderBottom: '1px dashed var(--slate-100)' }}>
              <div style={{ width: 32, height: 32, borderRadius: 8, background: 'var(--blue-50)', color: 'var(--blue)', display: 'grid', placeItems: 'center', flexShrink: 0 }}
                dangerouslySetInnerHTML={{ __html: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">${row.icon}</svg>` }}
              />
              <div>
                <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--navy-900)' }}>{row.title}</div>
                <div style={{ fontSize: 11, color: 'var(--slate-500)', marginTop: 2, fontFamily: 'JetBrains Mono, monospace' }}>{row.sub}</div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
