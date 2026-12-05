// printUtils.js  Shared Modal & Sticker Print Utilities (Eliminates duplicated handlePrint)
import { escapeHtml } from '../services/api/apiCore.js';

export function printCurrentModal() {
  document.body.classList.add('printing-modal');
  const cleanup = () => {
    document.body.classList.remove('printing-modal');
    window.removeEventListener('afterprint', cleanup);
  };
  window.addEventListener('afterprint', cleanup);
  setTimeout(() => {
    window.print();
    setTimeout(cleanup, 1000);
  }, 50);
}

export function printWindowNow() {
  window.print();
}

export function printElementInPopup(elementId, title, extraStyles = '') {
  const el = document.getElementById(elementId);
  if (!el) return window.print();
  const w = window.open('', '_blank', 'width=420,height=520');
  if (!w) return window.print();
  const safeTitle = escapeHtml(title || '');
  const safeStyles = String(extraStyles || '').replace(/<\s*\/\s*style/gi, '<\\/style');
  w.document.write(
    `<!DOCTYPE html><html dir="rtl" lang="ar-u-nu-latn"><head><meta charset="utf-8"><title>${safeTitle}</title>` +
    `<link rel="stylesheet" href="${window.location.origin}/static/vendor/fonts/fonts.css" />` +
    `<script src="${window.location.origin}/static/vendor/tailwindcss.js"></script>` +
    `<style>${safeStyles}</style></head><body>${el.innerHTML}</body></html>`
  );
  w.document.close();
  w.focus();
  setTimeout(() => w.print(), 450);
}

export default { printCurrentModal, printWindowNow, printElementInPopup };
