import React, { useState } from 'react';
import { OfflineQrCode } from '../../../components/print/OfflineQrCode.jsx';
import KpiCard from '../../../components/ui/KpiCard.jsx';
import { resolveRoleFlags } from '../../../config/rbac.js';
import {
  confirmMfaApi, disableMfaApi, enrollMfaApi, getActiveStoredUser,
  logoutAllSessionsApi, logoutCurrentSessionApi, rotateJwtKeysApi,
} from '../../../services/api/sec1Api.js';

const INP = 'mt-1 w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-mono';

export function AccountSecurityTab({ currentUser = null, showToast }) {
  const user = getActiveStoredUser(currentUser);
  const { isPlatformSuperAdmin, isAdmin, isAccountant } = resolveRoleFlags(user?.role);
  const authorized = isAdmin || isAccountant;

  const [mfaEnabled, setMfaEnabled] = useState(Boolean(user?.mfa_enabled));
  const [enrollment, setEnrollment] = useState(null);
  const [confirmCode, setConfirmCode] = useState('');
  const [disableMode, setDisableMode] = useState('totp');
  const [disableInput, setDisableInput] = useState('');
  const [rotationResult, setRotationResult] = useState(null);
  const [busy, setBusy] = useState(false);

  const syncStoredMfa = (enabled) => {
    setMfaEnabled(enabled);
    try {
      const raw = JSON.parse(localStorage.getItem('erp_active_user') || 'null');
      if (raw && typeof raw === 'object') localStorage.setItem('erp_active_user', JSON.stringify({ ...raw, mfa_enabled: enabled }));
    } catch { /* ignore storage errors */ }
  };

  const runSecAction = async (fn, fallbackMsg, onSuccess) => {
    setBusy(true);
    try {
      const res = await fn();
      if (onSuccess) await onSuccess(res);
    } catch (err) {
      if (showToast) showToast(err.message || fallbackMsg, 'error');
    } finally { setBusy(false); }
  };

  const handleEnroll = () => runSecAction(enrollMfaApi, 'تعذر تهيئة المصادقة الثنائية', (res) => {
    setEnrollment(res || null);
    setConfirmCode('');
    if (showToast) showToast('تم توليد سر TOTP ورموز الاسترداد  امسح رمز QR ثم أدخل الرمز للتفعيل');
  });

  const handleConfirm = (e) => {
    e.preventDefault();
    if (!confirmCode.trim()) return;
    runSecAction(() => confirmMfaApi(confirmCode.trim()), 'رمز التحقق غير صحيح أو منتهي الصلاحية', () => {
      syncStoredMfa(true); setEnrollment(null); setConfirmCode('');
      if (showToast) showToast('تم تفعيل المصادقة الثنائية (MFA) لحسابك بنجاح');
    });
  };

  const handleDisable = (e) => {
    e.preventDefault();
    if (!disableInput.trim() || !window.confirm('تعطيل المصادقة الثنائية سيؤدي إلى تدوير الجلسات النشطة. هل تريد المتابعة؟')) return;
    const payload = disableMode === 'backup' ? { backup_code: disableInput.trim() } : { code: disableInput.trim() };
    runSecAction(() => disableMfaApi(payload), 'تعذر تعطيل المصادقة الثنائية', () => {
      syncStoredMfa(false); setDisableInput('');
      if (showToast) showToast('تم تعطيل المصادقة الثنائية وتدوير إصدار الجلسات  يرجى إعادة تسجيل الدخول');
    });
  };

  const handleSessionAction = (allSessions) => {
    const msg = allSessions ? 'سيتم إنهاء جميع الجلسات المفتوحة لحسابك على كافة الأجهزة فوراً. هل أنت متأكد؟' : 'هل تريد إبطال التوكن وإنهاء الجلسة الحالية فوراً؟';
    if (!window.confirm(msg)) return;
    runSecAction(() => (allSessions ? logoutAllSessionsApi() : logoutCurrentSessionApi()), 'تعذر إنهاء الجلسة', () => {
      if (showToast) showToast(allSessions ? 'تم إبطال جميع جلسات الحساب بنجاح' : 'تم إنهاء الجلسة الحالية بنجاح');
      try { localStorage.removeItem('erp_active_user'); } catch { /* ignore */ }
      setTimeout(() => window.location.reload(), 900);
    });
  };

  const handleRotateKeys = () => {
    if (!window.confirm('تأكيد سيادي: هل تريد تدوير مفتاح توقيع RS256 للمنصة الآن؟')) return;
    runSecAction(rotateJwtKeysApi, 'تعذر تدوير مفاتيح التوقيع', (res) => {
      setRotationResult(res || { rotated: true });
      if (showToast) showToast('تم تدوير مفتاح التوقيع الرقمي (RS256) بنجاح');
    });
  };

  const copyBackupCodes = async () => {
    if (!enrollment?.backup_codes?.length) return;
    try { await navigator.clipboard.writeText(enrollment.backup_codes.join('\n')); if (showToast) showToast('تم نسخ رموز الاسترداد الثمانية إلى الحافظة'); }
    catch { if (showToast) showToast('تعذر النسخ التلقائي  يرجى حفظ الرموز يدوياً', 'error'); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  return (
    <div className="space-y-3 animate-fadeIn text-right select-none" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="الحساب النشط" value={user?.username || ''} chip={user?.role || ''} ltr />
        <KpiCard label="المصادقة الثنائية (MFA)" value={mfaEnabled ? 'مفعّلة (TOTP)' : 'غير مفعّلة'} tone={mfaEnabled ? 'emerald' : 'amber'} />
        <KpiCard label="حماية الجلسات" value="RS256 + JTI" tone="sky" ltr />
        <KpiCard label="مستوى الصلاحية" value={isPlatformSuperAdmin ? 'مدير المنصة السيادي' : (isAdmin ? 'المدير العام' : 'المحاسب المالي')} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 space-y-3">
          <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-2">
            <div>
              <h3 className="text-xs font-extrabold text-slate-900 dark:text-white">المصادقة الثنائية (TOTP / Authenticator)</h3>
              <p className="text-[10.5px] text-slate-500">حماية الحساب بتطبيق Authenticator مع 8 رموز استرداد طارئة</p>
            </div>
            <button type="button" disabled={busy} onClick={handleEnroll} className="lp-brand-cta h-8 px-3.5 rounded-full text-[11px] font-bold cursor-pointer disabled:opacity-50 shrink-0">
              {enrollment ? 'إعادة توليد السر' : (mfaEnabled ? 'إعادة تهيئة MFA' : 'بدء تفعيل MFA')}
            </button>
          </div>

          {enrollment && (
            <div className="space-y-3 bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800 rounded-xl p-3">
              <div className="flex flex-col sm:flex-row items-center gap-3">
                <div className="bg-white p-2 rounded-xl border border-slate-300 shrink-0">
                  <OfflineQrCode value={enrollment.otpauth_uri} size={132} alt="MFA TOTP QR" className="w-32 h-32" />
                </div>
                <div className="flex-1 space-y-1.5 text-xs min-w-0">
                  <div className="font-bold text-slate-800 dark:text-slate-100">1. امسح رمز QR أو أدخل المفتاح يدوياً:</div>
                  <div dir="ltr" className="font-mono text-[11px] p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 break-all select-text">{enrollment.secret}</div>
                  <div className="flex items-center justify-between pt-1">
                    <span className="font-bold text-[11px] text-amber-700 dark:text-amber-300">رموز الاسترداد الطارئة (تُعرض مرة واحدة):</span>
                    <button type="button" onClick={copyBackupCodes} className="h-6 px-2.5 rounded-full text-[10px] font-bold border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 cursor-pointer">نسخ الرموز</button>
                  </div>
                  <div dir="ltr" className="grid grid-cols-2 sm:grid-cols-4 gap-1 font-mono text-[10.5px] select-text">
                    {(enrollment.backup_codes || []).map((c) => <span key={c} className="px-2 py-1 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-center">{c}</span>)}
                  </div>
                </div>
              </div>
              <form onSubmit={handleConfirm} className="flex flex-wrap items-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800 text-[11px] font-bold">
                <label className="flex-1 min-w-[180px]">2. أدخل رمز التحقق من التطبيق (6 أرقام)<input value={confirmCode} onChange={(e) => setConfirmCode(e.target.value)} maxLength={8} dir="ltr" placeholder="123456" className={INP} required /></label>
                <button type="submit" disabled={busy} className="h-8 px-4 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer disabled:opacity-50">تأكيد وتفعيل MFA</button>
              </form>
            </div>
          )}

          <form onSubmit={handleDisable} className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2 text-[11px] font-bold">
            <div className="text-xs font-extrabold text-rose-700 dark:text-rose-400">تعطيل المصادقة الثنائية (يتطلب رمز تحقق ساري)</div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 items-end">
              <label>وسيلة التحقق<select value={disableMode} onChange={(e) => { setDisableMode(e.target.value); setDisableInput(''); }} className={INP}><option value="totp">رمز تطبيق (TOTP)</option><option value="backup">رمز استرداد (Backup)</option></select></label>
              <label>{disableMode === 'backup' ? 'رمز الاسترداد' : 'رمز TOTP (6 أرقام)'}<input value={disableInput} onChange={(e) => setDisableInput(e.target.value)} dir="ltr" placeholder={disableMode === 'backup' ? 'XXXX-XXXX' : '123456'} className={INP} required /></label>
              <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">تعطيل MFA</button>
            </div>
          </form>
        </div>

        <div className="space-y-3">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 space-y-3">
            <div className="border-b border-slate-200 dark:border-slate-800 pb-2">
              <h3 className="text-xs font-extrabold text-slate-900 dark:text-white">إدارة الجلسات والإبطال الفوري (Session Revocation)</h3>
              <p className="text-[10.5px] text-slate-500">إلغاء فوري لرموز JWT المخزّنة وإغلاق الجلسات المفتوحة على الأجهزة الأخرى</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button type="button" disabled={busy} onClick={() => handleSessionAction(false)} className="h-9 px-4 rounded-full text-xs font-bold border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100 cursor-pointer disabled:opacity-50">إنهاء الجلسة الحالية (Logout)</button>
              <button type="button" disabled={busy} onClick={() => handleSessionAction(true)} className="h-9 px-4 rounded-full text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">تسجيل الخروج من كافة الأجهزة (Logout All)</button>
            </div>
          </div>

          {isPlatformSuperAdmin && (
            <div className="bg-white dark:bg-slate-900 border border-indigo-200 dark:border-indigo-900/60 rounded-2xl p-4 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h3 className="text-xs font-extrabold text-indigo-800 dark:text-indigo-300">تدوير مفاتيح التوقيع السيادية (RS256 Key Rotation)</h3>
                  <p className="text-[10.5px] text-slate-500">صلاحية حصرية لمدير المنصة السيادي لتوليد مفتاح توقيع JWT جديد</p>
                </div>
                <button type="button" disabled={busy} onClick={handleRotateKeys} className="h-8 px-4 rounded-full text-xs font-bold bg-indigo-600 hover:bg-indigo-700 text-white cursor-pointer disabled:opacity-50 shrink-0">تدوير المفتاح الآن</button>
              </div>
              {rotationResult && (
                <pre dir="ltr" className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-[10px] font-mono overflow-x-auto select-text">{JSON.stringify(rotationResult, null, 2)}</pre>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default AccountSecurityTab;
