// themeBootstrap.js  Instant 1-Frame Atomic Theme Switcher & First-Run Guard

let themeSwitchSeq = 0;

export function applyThemeMode(nextMode, options = {}) {
  const mode = nextMode === 'dark' ? 'dark' : 'light';
  const root = document.documentElement;
  const seq = ++themeSwitchSeq;

  root.classList.add('lp-theme-switching');
  root.classList.toggle('dark', mode === 'dark');
  root.style.colorScheme = mode;
  try { localStorage.setItem('lp_theme', mode); } catch (e) {}

  // Commit style recalculation in one single atomic frame with zero transitions
  void root.offsetWidth;

  requestAnimationFrame(() => {
    if (seq === themeSwitchSeq) {
      root.classList.remove('lp-theme-switching');
    }
  });

  window.dispatchEvent(new CustomEvent('lp:themeChanged', { detail: { theme: mode } }));

  if (typeof options.onPersist === 'function') {
    setTimeout(() => {
      try { options.onPersist(mode); } catch (e) {}
    }, 150);
  }
  return mode;
}

export function initThemeAndResetGuard() {
  try {
    const theme = localStorage.getItem('lp_theme') || 'light';
    const isDark = theme === 'dark';
    document.documentElement.classList.toggle('dark', isDark);
    document.documentElement.style.colorScheme = isDark ? 'dark' : 'light';
  } catch (e) {}

  try {
    const RESET_KEY = 'RESET_V1';
    if (!localStorage.getItem(RESET_KEY)) {
      try { localStorage.clear(); } catch (e) {}
      try { if (typeof sessionStorage !== 'undefined') sessionStorage.clear(); } catch (e) {}
      try {
        if (window.indexedDB && indexedDB.databases) {
          indexedDB.databases().then((dbs) => {
            if (dbs && dbs.length) {
              dbs.forEach((db) => { if (db.name) indexedDB.deleteDatabase(db.name); });
            }
          }).catch(() => {});
        }
      } catch (e) {}
      try { localStorage.setItem(RESET_KEY, 'true'); } catch (e) {}
    }
  } catch (e) {}
}
