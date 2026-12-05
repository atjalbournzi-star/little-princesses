// QuickJumpModal.jsx — Ctrl+K Command Palette for Fast Navigation Across RBAC Screens

import React, { useState, useEffect, useMemo, useRef } from 'react';
import AppModal from '../ui/AppModal.jsx';

export function QuickJumpModal({ isOpen, screens = [], onClose = () => {}, onSelect = () => {} }) {
  const [query, setQuery] = useState('');
  const inputRef = useRef(null);

  useEffect(() => {
    if (isOpen) {
      setQuery('');
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [isOpen]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return screens;
    return screens.filter(
      (s) =>
        s.label.toLowerCase().includes(q) ||
        s.suiteTitle.toLowerCase().includes(q) ||
        s.id.toLowerCase().includes(q)
    );
  }, [screens, query]);

  if (!isOpen) return null;

  return (
    <AppModal
      isOpen={isOpen}
      onClose={onClose}
      variant="bare"
      zIndexClass="z-50"
      backdropClassName="lp-crystal-modal-scrim items-start pt-20 px-4"
      backdropProps={{ role: 'dialog', 'aria-modal': 'true', 'aria-label': "القفز السريع للشاشات" }}
    >
      <div
        className="w-full max-w-lg rounded-2xl overflow-hidden shadow-2xl border"
        style={{
          backgroundColor: 'var(--lp-plum-blob-dark)',
          borderColor: 'var(--lp-radial-glass-border)',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div
          className="p-3 border-b flex items-center gap-2"
          style={{ borderColor: 'var(--lp-radial-glass-border)' }}
        >
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') onClose();
              if (e.key === 'Enter' && filtered[0]) {
                onSelect(filtered[0].id);
                onClose();
              }
            }}
            placeholder="ابحث عن شاشة أو قسم (مثال: العملاء، السندات، المقاسات)..."
            className="lp-crystal-input w-full px-3 py-2 rounded-xl text-sm outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            className="lp-radial-pill-btn no-lift px-2.5 py-2 rounded-xl text-xs font-bold cursor-pointer shrink-0"
          >
            Esc
          </button>
        </div>

        <div className="max-h-72 overflow-y-auto p-2 space-y-1 custom-scrollbar">
          {filtered.length === 0 ? (
            <p className="text-center text-xs py-6 lp-radial-text-muted">لا توجد شاشة مطابقة للبحث.</p>
          ) : (
            filtered.map((screen) => {
              const IconComp = screen.icon;
              return (
                <button
                  key={screen.id}
                  type="button"
                  onClick={() => {
                    onSelect(screen.id);
                    onClose();
                  }}
                  className="lp-radial-subscreen-btn no-lift w-full px-3 py-2.5 rounded-xl flex items-center justify-between gap-2 text-right cursor-pointer"
                >
                  <span className="flex items-center gap-2.5 min-w-0">
                    {IconComp && <IconComp className="w-4 h-4 shrink-0" />}
                    <span className="text-xs font-bold truncate">{screen.label}</span>
                  </span>
                  <span className="text-[11px] lp-radial-text-accent font-semibold shrink-0">
                    {screen.suiteTitle}
                  </span>
                </button>
              );
            })
          )}
        </div>
      </div>
    </AppModal>
  );
}

export default QuickJumpModal;
