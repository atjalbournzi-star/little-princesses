// src/features/customers/components/LatinDateInput.jsx
// حقل تاريخ موحّد بالأرقام القياسية (0-9) بصيغة YYYY-MM-DD لمنع الأرقام الشرقية والقناع المختلط
import React, { useRef } from 'react';
import { toLatinDigits, normalizeIsoDate } from '../utils/customerValidation.js';

export function LatinDateInput({
  value = '',
  onChange,
  className = '',
  placeholder = 'YYYY-MM-DD',
  ariaLabel = 'التاريخ',
  disabled = false,
}) {
  const pickerRef = useRef(null);
  const displayVal = toLatinDigits(value).slice(0, 10);
  const pickerVal = /^\d{4}-\d{2}-\d{2}$/.test(displayVal) ? displayVal : '';

  const handleTextChange = (e) => {
    const raw = toLatinDigits(e.target.value).replace(/[^\d-]/g, '').slice(0, 10);
    onChange && onChange(raw);
  };

  const handleBlur = () => {
    if (!displayVal) return;
    const normalized = normalizeIsoDate(displayVal);
    if (normalized !== value) onChange && onChange(normalized);
  };

  const openPicker = () => {
    if (disabled || !pickerRef.current) return;
    try {
      if (typeof pickerRef.current.showPicker === 'function') {
        pickerRef.current.showPicker();
      } else {
        pickerRef.current.focus();
        pickerRef.current.click();
      }
    } catch (e) {
      pickerRef.current.focus();
    }
  };

  return (
    <div className="relative flex items-center w-full" dir="ltr">
      <input
        type="text"
        inputMode="numeric"
        lang="en"
        dir="ltr"
        disabled={disabled}
        aria-label={ariaLabel}
        placeholder={placeholder}
        value={displayVal}
        onChange={handleTextChange}
        onBlur={handleBlur}
        style={{ direction: 'ltr', unicodeBidi: 'isolate', fontVariantNumeric: 'lining-nums tabular-nums' }}
        className={`${className} font-mono tabular-nums text-left ltr-num pr-8`}
      />
      <button
        type="button"
        disabled={disabled}
        onClick={openPicker}
        title="اختيار التاريخ من التقويم"
        className="absolute right-1.5 top-1/2 -translate-y-1/2 w-6 h-6 flex items-center justify-center rounded text-slate-500 hover:text-fuchsia-600 dark:text-slate-400 dark:hover:text-pink-400 hover:bg-slate-100 dark:hover:bg-slate-800 transition cursor-pointer disabled:opacity-40"
      >
        <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
          <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
          <line x1="16" y1="2" x2="16" y2="6" />
          <line x1="8" y1="2" x2="8" y2="6" />
          <line x1="3" y1="10" x2="21" y2="10" />
        </svg>
      </button>
      <input
        ref={pickerRef}
        type="date"
        tabIndex={-1}
        aria-hidden="true"
        value={pickerVal}
        onChange={(e) => onChange && onChange(normalizeIsoDate(e.target.value))}
        className="sr-only"
      />
    </div>
  );
}

export default LatinDateInput;
