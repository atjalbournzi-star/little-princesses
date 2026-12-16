// usePosFastOps.js  High-Speed POS Shortcuts (F2/F4/F8/Esc), Cart Hold/Resume & HID Barcode Scanner
import { useState, useEffect, useRef, useCallback } from 'react';
import { getActiveTenantId } from '../../../services/api/apiCore.js';

const SCAN_MAX_GAP_MS = 55;
const SCAN_MIN_CHARS = 5;

const heldStorageKey = () => {
  const tid = (typeof getActiveTenantId === 'function' ? getActiveTenantId() : 'default') || 'default';
  return `lp_pos_held_carts:${tid}`;
};

const readHeldCarts = () => {
  try {
    const raw = localStorage.getItem(heldStorageKey());
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
};

const writeHeldCarts = (items) => {
  try {
    localStorage.setItem(heldStorageKey(), JSON.stringify(items.slice(-10)));
  } catch {
    // ignore storage restrictions
  }
};

export function usePosFastOps({
  enabled = true,
  cart = [],
  setCart,
  barcodeInputRef,
  onBarcodeScanned,
  onTriggerCheckout,
  onEscape,
  showToast,
}) {
  const [heldCount, setHeldCount] = useState(() => readHeldCarts().length);
  const scanBufRef = useRef('');
  const lastKeyTsRef = useRef(0);

  const holdOrResumeCart = useCallback(() => {
    const list = readHeldCarts();
    if (Array.isArray(cart) && cart.length > 0) {
      const next = [...list, { savedAt: Date.now(), items: cart }];
      writeHeldCarts(next);
      setHeldCount(next.length);
      if (typeof setCart === 'function') setCart([]);
      if (showToast) showToast(`تم تعليق السلة مؤقتاً (${next.length} سلة معلّقة)  اضغط F8 للاسترجاع`);
      return;
    }
    if (list.length === 0) {
      if (showToast) showToast('لا توجد سلة معلّقة للاسترجاع', 'info');
      return;
    }
    const latest = list[list.length - 1];
    const rem = list.slice(0, -1);
    writeHeldCarts(rem);
    setHeldCount(rem.length);
    if (typeof setCart === 'function') setCart(latest?.items || []);
    if (showToast) showToast('تم استرجاع السلة المعلّقة بنجاح');
  }, [cart, setCart, showToast]);

  useEffect(() => {
    if (!enabled || typeof window === 'undefined') return undefined;
    const actions = {
      F2: () => {
        if (barcodeInputRef?.current) {
          barcodeInputRef.current.focus();
          barcodeInputRef.current.select();
        }
      },
      F4: () => {
        if (Array.isArray(cart) && cart.length > 0 && typeof onTriggerCheckout === 'function') {
          onTriggerCheckout();
        }
      },
      F8: () => holdOrResumeCart(),
      Escape: () => { if (typeof onEscape === 'function') onEscape(); },
    };

    const onKeyDown = (e) => {
      const fn = actions[e.key];
      if (fn) {
        if (e.key !== 'Escape') e.preventDefault();
        fn();
        return;
      }
      const tag = String(e.target?.tagName || '').toLowerCase();
      const isEditable = tag === 'input' || tag === 'textarea' || tag === 'select' || e.target?.isContentEditable;
      if (isEditable || e.ctrlKey || e.altKey || e.metaKey) return;

      const now = performance.now();
      if (e.key === 'Enter') {
        const code = scanBufRef.current.trim();
        scanBufRef.current = '';
        if (code.length >= SCAN_MIN_CHARS && (now - lastKeyTsRef.current) <= 120 && typeof onBarcodeScanned === 'function') {
          e.preventDefault();
          onBarcodeScanned(code);
        }
        return;
      }
      if (e.key && e.key.length === 1) {
        if (now - lastKeyTsRef.current > SCAN_MAX_GAP_MS) scanBufRef.current = '';
        scanBufRef.current += e.key;
        lastKeyTsRef.current = now;
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [enabled, cart, barcodeInputRef, onBarcodeScanned, onTriggerCheckout, onEscape, holdOrResumeCart]);

  return { heldCount, holdOrResumeCart };
}

export default usePosFastOps;
