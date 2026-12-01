// themeBootstrap.js — Theme initializer and first-run storage purge (RESET_V1)

export function initThemeAndResetGuard() {
  try {
    const theme = localStorage.getItem('lp_theme') || 'light';
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    }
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
              dbs.forEach((db) => {
                if (db.name) indexedDB.deleteDatabase(db.name);
              });
            }
          }).catch(() => {});
        }
      } catch (e) {}
      try { localStorage.setItem(RESET_KEY, 'true'); } catch (e) {}
    }
  } catch (e) {}
}
