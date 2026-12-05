// printUtils.js  Shared Modal & Sticker Print Utilities (Eliminates duplicated handlePrint)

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
  w.document.write(
    `<!DOCTYPE html><html dir="rtl" lang="ar-u-nu-latn"><head><meta charset="utf-8"><title>${title}</title>` +
    `<link rel="stylesheet" href="${window.location.origin}/static/vendor/fonts/fonts.css" />` +
    `<script src="${window.location.origin}/static/vendor/tailwindcss.js"></script>` +
    `<style>${extraStyles}</style></head><body>${el.innerHTML}</body></html>`
  );
  w.document.close();
  w.focus();
  setTimeout(() => w.print(), 450);
}

export default { printCurrentModal, printWindowNow, printElementInPopup };
