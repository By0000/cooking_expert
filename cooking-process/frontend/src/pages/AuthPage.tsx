import { useState } from 'react';

interface AuthPageProps {
  onLogin: (username: string) => void;
}

type AuthMode = 'login' | 'register';

export default function AuthPage({ onLogin }: AuthPageProps) {
  const [mode, setMode] = useState<AuthMode>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [remember, setRemember] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [shake, setShake] = useState(false);

  function triggerShake() {
    setShake(true);
    setTimeout(() => setShake(false), 500);
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');

    if (!username.trim()) {
      setError('请输入用户名');
      triggerShake();
      return;
    }
    if (password.length < 6) {
      setError('密码至少 6 位');
      triggerShake();
      return;
    }
    if (mode === 'register') {
      if (password !== confirmPassword) {
        setError('两次密码不一致');
        triggerShake();
        return;
      }
    }

    setLoading(true);
    setTimeout(() => {
      setLoading(false);
      if (mode === 'login') {
        // Built-in demo account
        if (username === 'admin' && password === 'admin123') {
          // pass through
        } else {
          const stored = localStorage.getItem(`culinary_user_${username}`);
          if (!stored) {
            setError('用户不存在，请先注册');
            triggerShake();
            return;
          }
          const user = JSON.parse(stored);
          if (user.password !== password) {
            setError('密码错误');
            triggerShake();
            return;
          }
        }
      } else {
        const existing = localStorage.getItem(`culinary_user_${username}`);
        if (existing) {
          setError('用户名已被占用');
          triggerShake();
          return;
        }
        localStorage.setItem(`culinary_user_${username}`, JSON.stringify({ username, password }));
      }

      const session = { username, loginAt: Date.now() };
      if (remember) {
        localStorage.setItem('culinary_session', JSON.stringify(session));
      } else {
        sessionStorage.setItem('culinary_session', JSON.stringify(session));
      }
      onLogin(username);
    }, 800);
  }

  function switchMode(m: AuthMode) {
    setMode(m);
    setError('');
    setPassword('');
    setConfirmPassword('');
  }

  return (
    <div style={{
      minHeight: '100vh',
      background: 'linear-gradient(135deg, #0f172a 0%, #1e293b 40%, #0f172a 100%)',
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      padding: 24, position: 'relative', overflow: 'hidden',
    }}>
      {/* Background decoration */}
      <div style={{ position: 'absolute', top: -120, right: -120, width: 400, height: 400, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(249,115,22,0.12), transparent)', pointerEvents: 'none' }} />
      <div style={{ position: 'absolute', bottom: -80, left: -80, width: 300, height: 300, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(59,130,246,0.12), transparent)', pointerEvents: 'none' }} />

      <div style={{
        width: '100%', maxWidth: 440,
        animation: shake ? 'auth-shake 0.4s ease' : undefined,
      }}>
        {/* Logo */}
        <div style={{ textAlign: 'center', marginBottom: 32 }}>
          <div style={{
            width: 56, height: 56, borderRadius: 16,
            background: 'linear-gradient(135deg, #f97316, #fb923c)',
            display: 'inline-grid', placeItems: 'center',
            boxShadow: '0 8px 24px rgba(249,115,22,0.4)',
            marginBottom: 16,
          }}>
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M6 13a4 4 0 0 1 12 0v5H6z"/><path d="M9 9a3 3 0 0 1 6 0"/>
            </svg>
          </div>
          <div style={{ color: 'white', fontSize: 22, fontWeight: 700, fontFamily: 'Inter, sans-serif' }}>烹饪工艺数字化系统</div>
          <div style={{ color: '#64748b', fontSize: 11, marginTop: 4, letterSpacing: '2px', textTransform: 'uppercase' }}>CULINARY · OS</div>
        </div>

        {/* Card */}
        <div style={{
          background: 'white', borderRadius: 16,
          boxShadow: '0 24px 48px rgba(0,0,0,0.3)',
          overflow: 'hidden',
        }}>
          {/* Tab switcher */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', borderBottom: '1px solid #e2e8f0' }}>
            {(['login', 'register'] as AuthMode[]).map(m => (
              <button
                key={m}
                onClick={() => switchMode(m)}
                style={{
                  padding: '16px 0', border: 'none', cursor: 'pointer', fontFamily: 'inherit',
                  fontSize: 14, fontWeight: 600,
                  background: mode === m ? 'white' : '#f8fafc',
                  color: mode === m ? '#0f172a' : '#94a3b8',
                  borderBottom: mode === m ? '2px solid #f97316' : '2px solid transparent',
                  transition: 'all .15s',
                }}
              >
                {m === 'login' ? '登录' : '注册'}
              </button>
            ))}
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} style={{ padding: '28px 32px 32px' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              {/* Username */}
              <div>
                <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: '#475569', marginBottom: 6 }}>用户名</label>
                <div style={{ position: 'relative' }}>
                  <div style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: '#94a3b8', pointerEvents: 'none' }}>
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
                  </div>
                  <input
                    value={username}
                    onChange={e => setUsername(e.target.value)}
                    placeholder="请输入用户名"
                    autoComplete="username"
                    style={{
                      width: '100%', padding: '10px 12px 10px 38px',
                      border: '1px solid #e2e8f0', borderRadius: 8, fontSize: 13,
                      fontFamily: 'inherit', outline: 'none', color: '#0f172a',
                      transition: 'border-color .15s',
                    }}
                    onFocus={e => (e.target.style.borderColor = '#3b82f6')}
                    onBlur={e => (e.target.style.borderColor = '#e2e8f0')}
                  />
                </div>
              </div>

              {/* Password */}
              <div>
                <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: '#475569', marginBottom: 6 }}>密码</label>
                <div style={{ position: 'relative' }}>
                  <div style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: '#94a3b8', pointerEvents: 'none' }}>
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
                  </div>
                  <input
                    type="password"
                    value={password}
                    onChange={e => setPassword(e.target.value)}
                    placeholder="请输入密码（至少 6 位）"
                    autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                    style={{
                      width: '100%', padding: '10px 12px 10px 38px',
                      border: '1px solid #e2e8f0', borderRadius: 8, fontSize: 13,
                      fontFamily: 'inherit', outline: 'none', color: '#0f172a',
                      transition: 'border-color .15s',
                    }}
                    onFocus={e => (e.target.style.borderColor = '#3b82f6')}
                    onBlur={e => (e.target.style.borderColor = '#e2e8f0')}
                  />
                </div>
              </div>

              {/* Confirm password (register only) */}
              {mode === 'register' && (
                <div>
                  <label style={{ display: 'block', fontSize: 12, fontWeight: 600, color: '#475569', marginBottom: 6 }}>确认密码</label>
                  <div style={{ position: 'relative' }}>
                    <div style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: '#94a3b8', pointerEvents: 'none' }}>
                      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
                    </div>
                    <input
                      type="password"
                      value={confirmPassword}
                      onChange={e => setConfirmPassword(e.target.value)}
                      placeholder="再次输入密码"
                      autoComplete="new-password"
                      style={{
                        width: '100%', padding: '10px 12px 10px 38px',
                        border: `1px solid ${confirmPassword && confirmPassword !== password ? '#ef4444' : '#e2e8f0'}`,
                        borderRadius: 8, fontSize: 13,
                        fontFamily: 'inherit', outline: 'none', color: '#0f172a',
                        transition: 'border-color .15s',
                      }}
                      onFocus={e => (e.target.style.borderColor = '#3b82f6')}
                      onBlur={e => (e.target.style.borderColor = confirmPassword && confirmPassword !== password ? '#ef4444' : '#e2e8f0')}
                    />
                  </div>
                  {confirmPassword && confirmPassword !== password && (
                    <div style={{ fontSize: 11, color: '#ef4444', marginTop: 4 }}>两次密码不一致</div>
                  )}
                </div>
              )}

              {/* Error message */}
              {error && (
                <div style={{
                  background: '#fee2e2', border: '1px solid #fca5a5', borderRadius: 8,
                  padding: '10px 12px', fontSize: 12, color: '#dc2626',
                  display: 'flex', alignItems: 'center', gap: 8,
                }}>
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
                  {error}
                </div>
              )}

              {/* Remember + forgot (login only) */}
              {mode === 'login' && (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontSize: 12, color: '#64748b' }}>
                    <input
                      type="checkbox"
                      checked={remember}
                      onChange={e => setRemember(e.target.checked)}
                      style={{ accentColor: '#3b82f6', width: 14, height: 14 }}
                    />
                    记住我
                  </label>
                  <button type="button" style={{ fontSize: 12, color: '#3b82f6', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'inherit' }}>
                    忘记密码？
                  </button>
                </div>
              )}

              {/* Submit button */}
              <button
                type="submit"
                disabled={loading}
                style={{
                  width: '100%', height: 44, borderRadius: 8, border: 'none',
                  background: loading ? '#94a3b8' : 'linear-gradient(135deg, #f97316, #ea580c)',
                  color: 'white', fontSize: 14, fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer',
                  fontFamily: 'inherit', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
                  boxShadow: loading ? 'none' : '0 4px 14px rgba(249,115,22,0.4)',
                  transition: 'all .15s',
                  marginTop: 4,
                }}
              >
                {loading ? (
                  <>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" style={{ animation: 'auth-spin 0.8s linear infinite' }}>
                      <path d="M21 12a9 9 0 1 1-6.219-8.56"/>
                    </svg>
                    处理中…
                  </>
                ) : mode === 'login' ? '登 录' : '注 册'}
              </button>
            </div>

            {/* Switch hint */}
            <div style={{ textAlign: 'center', marginTop: 20, fontSize: 12, color: '#94a3b8' }}>
              {mode === 'login' ? (
                <>还没有账号？<button type="button" onClick={() => switchMode('register')} style={{ color: '#3b82f6', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'inherit', fontSize: 12, fontWeight: 600 }}>立即注册</button></>
              ) : (
                <>已有账号？<button type="button" onClick={() => switchMode('login')} style={{ color: '#3b82f6', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'inherit', fontSize: 12, fontWeight: 600 }}>返回登录</button></>
              )}
            </div>
          </form>
        </div>

        {/* Demo hint */}
        <div style={{ textAlign: 'center', marginTop: 16, padding: '10px 16px', background: 'rgba(59,130,246,0.1)', borderRadius: 8, border: '1px solid rgba(59,130,246,0.2)' }}>
          <span style={{ fontSize: 11, color: '#93c5fd' }}>演示账号：<b style={{ color: 'white' }}>admin</b> &nbsp;/&nbsp; 密码：<b style={{ color: 'white' }}>admin123</b></span>
        </div>

        {/* Footer */}
        <div style={{ textAlign: 'center', marginTop: 16, fontSize: 11, color: '#334155', letterSpacing: '0.5px' }}>
          v2.1.0 · Culinary OS · 烹饪工艺数字化系统
        </div>
      </div>

      <style>{`
        @keyframes auth-shake {
          0%, 100% { transform: translateX(0); }
          20% { transform: translateX(-8px); }
          40% { transform: translateX(8px); }
          60% { transform: translateX(-5px); }
          80% { transform: translateX(5px); }
        }
        @keyframes auth-spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
}
