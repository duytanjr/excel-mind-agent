import React, { useState } from 'react';
import { Loader2, Sparkles, Lock, Mail } from 'lucide-react';
import { apiService } from '../services/api';

interface AuthOverlayProps {
  onAuthSuccess: (token: string, email: string) => void;
  onBypass: () => void;
}

export const AuthOverlay: React.FC<AuthOverlayProps> = ({ onAuthSuccess, onBypass }) => {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);

    if (!email || !password) {
      setErrorMsg('Vui lòng điền đầy đủ email và mật khẩu.');
      return;
    }

    if (mode === 'register' && password !== confirmPassword) {
      setErrorMsg('Mật khẩu xác nhận không trùng khớp.');
      return;
    }

    setLoading(true);
    try {
      if (mode === 'register') {
        await apiService.register(email, password);
        setSuccessMsg('Đăng ký tài khoản thành công! Đang tự động đăng nhập...');
        // Auto login after registration
        const authData = await apiService.login(email, password);
        localStorage.setItem('access_token', authData.access_token);
        localStorage.setItem('user_email', email);
        setTimeout(() => {
          onAuthSuccess(authData.access_token, email);
        }, 1000);
      } else {
        const authData = await apiService.login(email, password);
        localStorage.setItem('access_token', authData.access_token);
        localStorage.setItem('user_email', email);
        onAuthSuccess(authData.access_token, email);
      }
    } catch (err: any) {
      console.error('Auth error:', err);
      const detail = err.response?.data?.detail || 'Đã xảy ra lỗi trong quá trình xác thực. Vui lòng thử lại.';
      setErrorMsg(Array.isArray(detail) ? detail[0]?.msg : detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      backgroundColor: 'rgba(246, 246, 243, 0.95)', // Beautiful cream overlay
      zIndex: 9999,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '20px',
      backdropFilter: 'blur(8px)',
    }}>
      <div className="obsidian-card animate-pop-in" style={{
        width: '100%',
        maxWidth: '440px',
        padding: '40px 32px',
        backgroundColor: '#ffffff',
        border: '1px solid var(--hairline-strong)',
        boxShadow: '0 20px 40px rgba(0, 0, 0, 0.05)',
        textAlign: 'center',
        display: 'flex',
        flexDirection: 'column',
        gap: '24px'
      }}>
        
        {/* Logo Branding */}
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px' }}>
          <div style={{
            width: '48px',
            height: '48px',
            borderRadius: '50%',
            backgroundColor: 'var(--link)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#ffffff',
            fontWeight: 700,
            fontSize: '24px',
            fontFamily: 'var(--font-display)',
            boxShadow: '0 8px 16px rgba(230, 0, 35, 0.2)'
          }}>
            E
          </div>
          <div>
            <h2 style={{ border: 'none', margin: '0 0 4px 0', padding: 0, fontSize: '22px', fontWeight: 700 }}>
              Chào mừng bạn đến với ExcelMind
            </h2>
            <p style={{ margin: 0, fontSize: '13px', color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>
              AI BUSINESS ANALYST SUITE
            </p>
          </div>
        </div>

        {/* Auth form */}
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px', textAlign: 'left' }}>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '10px', fontWeight: 600, color: 'var(--muted)', display: 'block', marginBottom: '6px', textTransform: 'uppercase' }}>
              📧 Địa chỉ Email
            </label>
            <div style={{ position: 'relative' }}>
              <Mail size={16} style={{ position: 'absolute', left: '14px', top: '14px', color: 'var(--muted-soft)' }} />
              <input
                type="email"
                className="flat-input"
                placeholder="name@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                style={{ paddingLeft: '42px' }}
                disabled={loading}
              />
            </div>
          </div>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '10px', fontWeight: 600, color: 'var(--muted)', display: 'block', marginBottom: '6px', textTransform: 'uppercase' }}>
              🔒 Mật khẩu
            </label>
            <div style={{ position: 'relative' }}>
              <Lock size={16} style={{ position: 'absolute', left: '14px', top: '14px', color: 'var(--muted-soft)' }} />
              <input
                type="password"
                className="flat-input"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{ paddingLeft: '42px' }}
                disabled={loading}
              />
            </div>
          </div>

          {mode === 'register' && (
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '10px', fontWeight: 600, color: 'var(--muted)', display: 'block', marginBottom: '6px', textTransform: 'uppercase' }}>
                🔒 Xác nhận mật khẩu
              </label>
              <div style={{ position: 'relative' }}>
                <Lock size={16} style={{ position: 'absolute', left: '14px', top: '14px', color: 'var(--muted-soft)' }} />
                <input
                  type="password"
                  className="flat-input"
                  placeholder="••••••••"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  style={{ paddingLeft: '42px' }}
                  disabled={loading}
                />
              </div>
            </div>
          )}

          {errorMsg && (
            <div style={{
              backgroundColor: 'rgba(239, 68, 68, 0.05)',
              borderLeft: '4px solid var(--danger)',
              padding: '12px 16px',
              color: 'var(--danger)',
              fontSize: '13px',
              borderRadius: '4px'
            }}>
              {errorMsg}
            </div>
          )}

          {successMsg && (
            <div style={{
              backgroundColor: 'rgba(95, 166, 87, 0.05)',
              borderLeft: '4px solid var(--success)',
              padding: '12px 16px',
              color: 'var(--success)',
              fontSize: '13px',
              borderRadius: '4px'
            }}>
              {successMsg}
            </div>
          )}

          <button
            type="submit"
            className="pill-button"
            style={{ width: '100%', padding: '12px', marginTop: '8px' }}
            disabled={loading}
          >
            {loading ? (
              <Loader2 size={16} className="animate-spin" />
            ) : mode === 'login' ? (
              'Đăng nhập'
            ) : (
              'Đăng ký tài khoản mới'
            )}
          </button>
        </form>

        {/* Toggle Mode */}
        <div style={{ fontSize: '13px', color: 'var(--muted)' }}>
          {mode === 'login' ? (
            <>
              Bạn chưa có tài khoản?{' '}
              <span
                onClick={() => { setMode('register'); setErrorMsg(null); }}
                style={{ color: 'var(--link)', fontWeight: 600, cursor: 'pointer', textDecoration: 'underline' }}
              >
                Đăng ký ngay
              </span>
            </>
          ) : (
            <>
              Đã có tài khoản?{' '}
              <span
                onClick={() => { setMode('login'); setErrorMsg(null); }}
                style={{ color: 'var(--link)', fontWeight: 600, cursor: 'pointer', textDecoration: 'underline' }}
              >
                Đăng nhập
              </span>
            </>
          )}
        </div>

        {/* Divider */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div style={{ flex: 1, height: '1px', backgroundColor: 'var(--hairline)' }} />
          <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--muted-soft)', textTransform: 'uppercase' }}>HOẶC DÀNH CHO NHÀ PHÁT TRIỂN</span>
          <div style={{ flex: 1, height: '1px', backgroundColor: 'var(--hairline)' }} />
        </div>

        {/* Developer / Bypass option */}
        <button
          onClick={onBypass}
          className="pill-button pill-button-secondary"
          style={{ width: '100%', fontSize: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}
          disabled={loading}
        >
          <Sparkles size={14} style={{ color: 'var(--link)' }} /> Trải nghiệm nhanh (Developer Mode)
        </button>

      </div>
    </div>
  );
};
export default AuthOverlay;
