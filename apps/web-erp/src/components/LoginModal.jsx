import React, { useState, useEffect } from 'react';
import { authAPI } from '../services/api/authApi.js';
import { BrandService } from '../services/brandService.js';
import { PlumOrganicBackdrop } from './launcher/PlumOrganicBackdrop.jsx';
import AppModal from './ui/AppModal';

const readInitialTenantSlug = () => {
  try {
    const qp = typeof window !== 'undefined' ? new URLSearchParams(window.location.search).get('tenant') : '';
    return (qp || localStorage.getItem('lp_last_tenant_slug') || '').trim();
  } catch (e) {
    return '';
  }
};

export function LoginModal({ isOpen, onClose, onLoginSuccess, showToast }) {
  const [tenantSlug, setTenantSlug] = useState(readInitialTenantSlug);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const hasSession = typeof window !== 'undefined' && Boolean(window.localStorage && window.localStorage.getItem('erp_auth_token'));

  useEffect(() => {
    if (!isOpen) return;
    setPassword('');
    setError('');
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        if (hasSession && typeof onClose === 'function') onClose();
        else e.preventDefault();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, hasSession, onClose]);

  const [brandProfile, setBrandProfile] = useState(() => BrandService.getProfile());
  useEffect(() => {
    const onBrand = (e) => { if (e.detail) setBrandProfile(e.detail); };
    window.addEventListener('erp:brandProfileChanged', onBrand);
    return () => window.removeEventListener('erp:brandProfileChanged', onBrand);
  }, []);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!username.trim()) {
      setError('يرجى إدخال اسم المستخدم');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await authAPI.login(username.trim(), password, tenantSlug.trim());
      if (res && res.success) {
        if (showToast) showToast(`✅ ${res.message}`);
        onLoginSuccess(res.user);
        onClose();
      } else {
        setError(res?.message || 'اسم المستخدم أو كلمة المرور غير صحيحة');
      }
    } catch (err) {
      setError('حدث خطأ أثناء الاتصال بالخادم');
    } finally {
      setLoading(false);
    }
  };

  const brandName = brandProfile?.name || brandProfile?.company_name || '';
  const brandSubtitle = [brandName, brandProfile?.shortName || ''].filter(Boolean).join(' — ');
  const inputStyle = {
    backgroundColor: 'var(--lp-ws-surface-muted)',
    borderColor: 'var(--lp-ws-border)',
    color: 'var(--lp-ws-text)',
  };

  const cardNode = (
    <div
      className="relative z-10 w-full max-w-md max-h-[90vh] rounded-3xl shadow-2xl border overflow-hidden flex flex-col backdrop-blur-xl"
      style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-radial-glass-border)', color: 'var(--lp-ws-text)' }}
      onClick={(e) => e.stopPropagation()}
    >
      <div className="p-6 text-center relative shrink-0 border-b" style={{ backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)' }}>
        <div
          className="w-14 h-14 mx-auto mb-3 rounded-full border border-white/25 flex items-center justify-center text-xl shadow-lg overflow-hidden"
          style={{ background: 'linear-gradient(135deg, var(--lp-wedge-start) 0%, var(--lp-wedge-end) 100%)', color: 'var(--lp-white)' }}
        >
          {brandProfile.logoUrl ? (
            <img src={brandProfile.logoUrl} alt={brandName} className="w-full h-full object-contain p-1.5" />
          ) : (
            <svg viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-8 h-8">
              <path d="M10 56 C18 32 42 28 54 46 C64 62 52 78 39 71 C28 64 34 38 56 28 C74 20 94 34 87 60" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
              <path fillRule="evenodd" clipRule="evenodd" d="M32 84 L61.6 32.4 L70.5 17.9 C71.8 15.8 75.8 18.4 74.5 20.5 L65.4 34.8 Z M71.5 20.8 Q66.8 24.5 65.5 30.4 Q70.2 26.7 71.5 20.8 Z" fill="currentColor" />
            </svg>
          )}
        </div>
        <h2 className="text-base font-extrabold tracking-wide" style={{ color: 'var(--lp-ws-text)' }}>
          تسجيل الدخول للنظام الموحد
        </h2>
        {brandSubtitle && <p className="text-xs mt-1 font-semibold" style={{ color: 'var(--lp-ws-text-muted)' }}>{brandSubtitle}</p>}
        {hasSession && (
          <button
            type="button"
            onClick={onClose}
            className="no-lift absolute top-3.5 left-3.5 w-7 h-7 rounded-full border flex items-center justify-center transition cursor-pointer text-xs"
            style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)' }}
          >
            ✕
          </button>
        )}
      </div>

      <div className="overflow-y-auto flex-1 custom-scrollbar">
        <form onSubmit={handleSubmit} autoComplete="off" className="p-6 space-y-3.5">
          {error && (
            <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800/60 text-rose-700 dark:text-rose-300 text-xs font-bold flex items-center gap-2">
              <span>⚠️</span>
              <span>{error}</span>
            </div>
          )}

          <div>
            <label className="block text-xs font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>
              رمز الشركة / المنشأة (Company Code / Subdomain)
            </label>
            <input
              type="text"
              name="erp_tenant_slug_field"
              autoComplete="off"
              className="w-full h-10 px-3.5 rounded-xl border text-xs font-mono font-bold transition-all outline-none"
              style={inputStyle}
              placeholder="little-princesses (اختياري)"
              value={tenantSlug}
              onChange={(e) => setTenantSlug(e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, ''))}
            />
          </div>

          <div>
            <label className="block text-xs font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>
              اسم المستخدم (Username)
            </label>
            <input
              type="text"
              name="erp_username_field"
              autoComplete="off"
              className="w-full h-10 px-3.5 rounded-xl border text-xs font-bold transition-all outline-none"
              style={inputStyle}
              placeholder="أدخل اسم المستخدم"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </div>

          <div>
            <label className="block text-xs font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>
              كلمة المرور (Password)
            </label>
            <input
              type="password"
              autoComplete="current-password"
              className="w-full h-10 px-3.5 rounded-xl border text-xs font-mono font-bold transition-all outline-none"
              style={inputStyle}
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <div className="pt-1.5">
            <button
              type="submit"
              disabled={loading}
              className="lp-brand-cta w-full h-10 rounded-xl text-xs font-bold text-white shadow-md hover:shadow-lg transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
              style={{ background: 'linear-gradient(135deg, var(--lp-wedge-start) 0%, var(--lp-wedge-end) 100%)' }}
            >
              {loading ? <span>جاري تسجيل الدخول... ⏳</span> : <><span>🔐</span><span>تسجيل الدخول وتفعيل الصلاحيات</span></>}
            </button>
          </div>
        </form>
      </div>
    </div>
  );

  if (hasSession) {
    return <AppModal isOpen onClose={onClose} closeOnEscape={false} variant="bare" portal zIndexClass="z-[9999]" backdropClassName="p-3 sm:p-4 bg-black/60 backdrop-blur-[4px] animate-fadeIn">{cardNode}</AppModal>;
  }
  return (
    <AppModal isOpen closeOnBackdrop={false} closeOnEscape={false} variant="bare" portal zIndexClass="z-[9999]" backdropClassName="lp-radial-hub p-4 animate-fadeIn">
      <PlumOrganicBackdrop />
      <div className="lp-radial-ring-halo pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[380px] h-[380px] sm:w-[500px] sm:h-[500px] rounded-full opacity-80" aria-hidden="true" />
      {cardNode}
    </AppModal>
  );
}

export default LoginModal;
