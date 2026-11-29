/**
 * inputSanitizers.js - أداة تنقية المدخلات المركزية والحارس العام للحقول الرقمية والهواتف
 * Little Princesses ERP - Enterprise Input Guard
 */
(function (window) {
  'use strict';

  const normalizeDigits = (val) => {
    if (val === null || val === undefined) return '';
    return String(val)
      .replace(/[\u0660-\u0669]/g, (c) => String(c.charCodeAt(0) - 0x0660))
      .replace(/[\u06F0-\u06F9]/g, (c) => String(c.charCodeAt(0) - 0x06F0));
  };

  const sanitizePhone = (val) => {
    const s = normalizeDigits(val).trim();
    const hasPlus = s.startsWith('+');
    return (hasPlus ? '+' : '') + s.replace(/[^0-9]/g, '').slice(0, hasPlus ? 14 : 15);
  };

  const sanitizeInteger = (val) => normalizeDigits(val).replace(/[^0-9]/g, '');

  const sanitizeDecimal = (val, maxDecimals = 4) => {
    const cleaned = normalizeDigits(val).replace(/[^0-9.]/g, '');
    const dotIdx = cleaned.indexOf('.');
    if (dotIdx === -1) return cleaned;
    const decPart = cleaned.slice(dotIdx + 1).replace(/\./g, '');
    return `${cleaned.slice(0, dotIdx)}.${maxDecimals >= 0 ? decPart.slice(0, maxDecimals) : decPart}`;
  };

  const setNativeValue = (el, val) => {
    const desc = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value');
    if (desc && desc.set) desc.set.call(el, val);
    else el.value = val;
  };

  const getGuardMode = (el) => {
    if (!el || el.tagName !== 'INPUT') return null;
    const dn = el.dataset?.numeric;
    if (dn === 'phone' || dn === 'int' || dn === 'decimal') return dn;
    if (el.type === 'tel') return 'phone';
    if (el.type === 'number') return 'number';
    return null;
  };

  const applySanitizer = (el, rawVal) => {
    const mode = getGuardMode(el);
    if (!mode) return rawVal;
    if (mode === 'phone') {
      if (!el.getAttribute('inputmode')) el.setAttribute('inputmode', 'tel');
      if (el.getAttribute('dir') !== 'ltr') el.setAttribute('dir', 'ltr');
      return sanitizePhone(rawVal);
    }
    if (mode === 'int') {
      if (!el.getAttribute('inputmode')) el.setAttribute('inputmode', 'numeric');
      return sanitizeInteger(rawVal);
    }
    if (mode === 'decimal') {
      if (!el.getAttribute('inputmode')) el.setAttribute('inputmode', 'decimal');
      const maxD = el.dataset?.maxDecimals ? parseInt(el.dataset.maxDecimals, 10) : 4;
      return sanitizeDecimal(rawVal, isNaN(maxD) ? 4 : maxD);
    }
    return normalizeDigits(rawVal);
  };

  const installGlobalInputGuard = () => {
    if (typeof document === 'undefined' || window.__LP_INPUT_GUARD_INSTALLED__) return;
    window.__LP_INPUT_GUARD_INSTALLED__ = true;

    document.addEventListener('keydown', (e) => {
      const el = e.target, mode = getGuardMode(el);
      if (!mode || e.ctrlKey || e.metaKey || e.altKey || e.key.length !== 1) return;
      if (mode === 'number') {
        const allowNeg = el.dataset?.allowNegative === 'true';
        if (['e', 'E', '+'].includes(e.key) || (e.key === '-' && !allowNeg)) e.preventDefault();
        return;
      }
      const ch = normalizeDigits(e.key);
      if (mode === 'int' && !/^[0-9]$/.test(ch)) e.preventDefault();
      else if (mode === 'decimal' && (!/^[0-9.]$/.test(ch) || (ch === '.' && el.value.includes('.')))) e.preventDefault();
      else if (mode === 'phone') {
        const atStart = (el.selectionStart || 0) === 0;
        if (!/^[0-9+]$/.test(ch) || (ch === '+' && (!atStart || el.value.includes('+')))) e.preventDefault();
      }
    }, true);

    document.addEventListener('input', (e) => {
      const el = e.target;
      if (!getGuardMode(el)) return;
      const clean = applySanitizer(el, el.value);
      if (clean !== el.value) setNativeValue(el, clean);
    }, true);

    document.addEventListener('paste', (e) => {
      const el = e.target, mode = getGuardMode(el);
      if (!mode) return;
      const pasted = (e.clipboardData || window.clipboardData)?.getData('text');
      if (typeof pasted !== 'string') return;
      e.preventDefault();
      const s = el.selectionStart ?? el.value.length, end = el.selectionEnd ?? el.value.length;
      const nextRaw = mode === 'number'
        ? normalizeDigits(el.value.slice(0, s) + pasted + el.value.slice(end)).replace(/[eE+]/g, '')
        : el.value.slice(0, s) + pasted + el.value.slice(end);
      setNativeValue(el, applySanitizer(el, nextRaw));
      el.dispatchEvent(new Event('input', { bubbles: true }));
    }, true);

    document.addEventListener('wheel', (e) => {
      const el = e.target;
      if (el && el.tagName === 'INPUT' && el.type === 'number' && document.activeElement === el) e.preventDefault();
    }, { passive: false, capture: true });
  };

  installGlobalInputGuard();
  window.InputSanitizers = { normalizeDigits, sanitizePhone, sanitizeInteger, sanitizeDecimal, installGlobalInputGuard };
})(typeof window !== 'undefined' ? window : globalThis);
