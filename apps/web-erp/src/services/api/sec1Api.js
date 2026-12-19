// sec1Api.js - Unified API Client for UI-SEC1 (MFA TOTP, Session Revocation & RS256 Key Rotation)
import { ecoReq, getActiveStoredUser } from './eco1Api.js';

export { getActiveStoredUser };

export const enrollMfaApi = () =>
  ecoReq('/api/auth/mfa/enroll', { method: 'POST', body: {}, fallback: 'تعذر تهيئة المصادقة الثنائية (MFA)' });

export const confirmMfaApi = (code) =>
  ecoReq('/api/auth/mfa/confirm', { method: 'POST', body: { code }, fallback: 'تعذر تأكيد تفعيل المصادقة الثنائية' });

export const disableMfaApi = ({ code, backup_code }) =>
  ecoReq('/api/auth/mfa/disable', {
    method: 'POST',
    body: backup_code ? { backup_code } : { code },
    fallback: 'تعذر تعطيل المصادقة الثنائية',
  });

export const logoutCurrentSessionApi = () =>
  ecoReq('/api/auth/logout', { method: 'POST', body: {}, fallback: 'تعذر إنهاء الجلسة الحالية' });

export const logoutAllSessionsApi = () =>
  ecoReq('/api/auth/logout-all', { method: 'POST', body: {}, fallback: 'تعذر إنهاء جميع الجلسات النشطة' });

export const rotateJwtKeysApi = () =>
  ecoReq('/api/auth/keys/rotate', { method: 'POST', body: {}, fallback: 'تعذر تدوير مفاتيح التوقيع (RS256)' });
