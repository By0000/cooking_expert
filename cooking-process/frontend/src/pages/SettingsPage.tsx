import { useState } from 'react';

const NAV_ITEMS = [
  { cat: '个人', items: ['基础信息', '偏好', '通知'] },
  { cat: '系统', items: ['模型与算力', 'API 凭据', '数据与备份'] },
  { cat: '高级', items: ['日志级别', '实验功能'] },
];

export default function SettingsPage() {
  const [activeNav, setActiveNav] = useState('基础信息');
  const [realtimeLog, setRealtimeLog] = useState(true);
  const [role, setRole] = useState('系统管理员');
  const [theme, setTheme] = useState('浅色');

  return (
    <>
      <div className="ds-page-hero">
        <div className="ds-ph-icon plain">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="12" cy="12" r="3"/>
            <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>
          </svg>
        </div>
        <div>
          <div className="ds-ph-title">设置</div>
          <div className="ds-ph-sub">Settings · 系统级偏好与凭据管理</div>
        </div>
        <div className="ds-ph-actions">
          <button className="ds-btn ds-btn-ghost">取消</button>
          <button className="ds-btn ds-btn-blue">保存修改</button>
        </div>
      </div>

      <div className="ds-card" style={{ display: 'grid', gridTemplateColumns: '220px 1fr', minHeight: 640 }}>
        <div style={{ borderRight: '1px solid var(--slate-200)', padding: '18px 14px', display: 'flex', flexDirection: 'column', gap: 2 }}>
          {NAV_ITEMS.map(group => (
            <div key={group.cat}>
              <div style={{ fontSize: 10, color: 'var(--slate-400)', textTransform: 'uppercase', letterSpacing: '1.5px', padding: '12px 12px 4px' }}>{group.cat}</div>
              {group.items.map(item => (
                <button
                  key={item}
                  onClick={() => setActiveNav(item)}
                  style={{
                    padding: '9px 12px', fontSize: 12, borderRadius: 6, cursor: 'pointer',
                    display: 'flex', alignItems: 'center', gap: 8, width: '100%', textAlign: 'left',
                    background: activeNav === item ? 'var(--blue-50)' : 'transparent',
                    color: activeNav === item ? 'var(--blue)' : 'var(--slate-600)',
                    fontWeight: activeNav === item ? 600 : 400,
                    border: 'none', fontFamily: 'inherit',
                  }}
                >
                  {item}
                </button>
              ))}
            </div>
          ))}
        </div>

        <div style={{ padding: '24px 30px' }}>
          <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--navy-900)', marginBottom: 4 }}>基础信息</div>
          <div style={{ fontSize: 12, color: 'var(--slate-500)', marginBottom: 22 }}>这些信息将显示在导航栏与日志中。</div>

          {[
            {
              label: '显示名', desc: '导航与对话日志中的署名。',
              content: <input defaultValue="张主厨" style={{ width: '100%', maxWidth: 360, padding: '9px 12px', border: '1px solid var(--slate-200)', borderRadius: 6, fontSize: 12, fontFamily: 'inherit', outline: 'none' }} />
            },
            {
              label: '角色', desc: '影响可访问的功能与权限。',
              content: (
                <div style={{ display: 'inline-flex', border: '1px solid var(--slate-200)', borderRadius: 6, overflow: 'hidden' }}>
                  {['系统管理员', '主厨', '观察员'].map(r => (
                    <button key={r} onClick={() => setRole(r)} style={{ background: role === r ? 'var(--blue)' : 'white', border: 'none', padding: '7px 14px', fontSize: 11, cursor: 'pointer', color: role === r ? 'white' : 'var(--slate-500)', borderRight: '1px solid var(--slate-200)', fontFamily: 'inherit' }}>{r}</button>
                  ))}
                </div>
              )
            },
            {
              label: '主题模式', desc: '浅色 / 跟随系统 / 深色（深色模式建设中）。',
              content: (
                <div style={{ display: 'inline-flex', border: '1px solid var(--slate-200)', borderRadius: 6, overflow: 'hidden' }}>
                  {['浅色', '跟随系统', '深色'].map(t => (
                    <button key={t} onClick={() => setTheme(t)} style={{ background: theme === t ? 'var(--blue)' : 'white', border: 'none', padding: '7px 14px', fontSize: 11, cursor: 'pointer', color: theme === t ? 'white' : 'var(--slate-500)', borderRight: '1px solid var(--slate-200)', fontFamily: 'inherit' }}>{t}</button>
                  ))}
                </div>
              )
            },
            {
              label: '默认模型', desc: '所有新任务使用的解析模型。',
              content: (
                <select style={{ width: '100%', maxWidth: 360, padding: '9px 12px', border: '1px solid var(--slate-200)', borderRadius: 6, fontSize: 12, fontFamily: 'inherit', outline: 'none' }}>
                  <option>culinary-llm-7b (推荐)</option>
                  <option>culinary-llm-3b · 快速</option>
                  <option>culinary-llm-13b · 精准</option>
                </select>
              )
            },
            {
              label: '实时日志推送', desc: '在仪表盘和监控页面显示流式日志。',
              content: (
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <div
                    onClick={() => setRealtimeLog(!realtimeLog)}
                    style={{ width: 38, height: 22, background: realtimeLog ? 'var(--blue)' : 'var(--slate-200)', borderRadius: 11, position: 'relative', cursor: 'pointer', transition: 'background .2s' }}
                  >
                    <div style={{ position: 'absolute', top: 3, left: realtimeLog ? 19 : 3, width: 16, height: 16, background: 'white', borderRadius: '50%', boxShadow: '0 2px 4px rgba(0,0,0,0.2)', transition: 'left .2s' }} />
                  </div>
                  <span style={{ fontSize: 12, color: 'var(--slate-600)' }}>{realtimeLog ? '已开启' : '已关闭'}</span>
                </div>
              )
            },
            {
              label: 'API Key', desc: '用于第三方系统接入；妥善保管，请勿外泄。',
              content: (
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, maxWidth: 460 }}>
                  <code style={{ flex: 1, fontFamily: 'JetBrains Mono, monospace', background: 'var(--slate-50)', border: '1px solid var(--slate-200)', padding: '9px 12px', borderRadius: 6, fontSize: 12, color: 'var(--navy-700)' }}>cul_sk_*****************************4f12</code>
                  <button className="ds-btn ds-btn-ghost ds-btn-sm">复制</button>
                  <button className="ds-btn ds-btn-ghost ds-btn-sm">轮换</button>
                </div>
              )
            },
          ].map(row => (
            <div key={row.label} style={{ display: 'grid', gridTemplateColumns: '220px 1fr', gap: 24, padding: '18px 0', borderBottom: '1px solid var(--slate-100)' }}>
              <div>
                <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--navy-900)' }}>{row.label}</div>
                <div style={{ fontSize: 11, color: 'var(--slate-500)', marginTop: 4, lineHeight: 1.6 }}>{row.desc}</div>
              </div>
              <div>{row.content}</div>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
