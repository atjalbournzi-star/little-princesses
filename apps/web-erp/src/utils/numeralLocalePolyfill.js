// numeralLocalePolyfill.js — Global Standard Western Numerals (123) & Calendar Enforcer

const ARABIC_DIGITS = '٠١٢٣٤٥٦٧٨٩';

export function toLatinDigits(str) {
  if (str === null || str === undefined) return '';
  return String(str).replace(/[٠-٩]/g, (c) => {
    const idx = ARABIC_DIGITS.indexOf(c);
    return idx !== -1 ? idx : c;
  });
}

let installed = false;

export function installNumeralLocalePolyfill() {
  if (installed || typeof window === 'undefined') return;
  installed = true;

  const origNumToLocale = Number.prototype.toLocaleString;
  Number.prototype.toLocaleString = function (locales, options) {
    const target = (!locales || (typeof locales === 'string' && locales.startsWith('ar'))) ? 'en-US' : locales;
    return toLatinDigits(origNumToLocale.call(this, target, options));
  };

  const wrapDateProto = (origFn) => function (locales, options) {
    let target = locales;
    if (typeof target === 'string' && target.startsWith('ar') && target.indexOf('-u-nu-') === -1) {
      target = `${target}-u-nu-latn`;
    }
    return toLatinDigits(origFn.call(this, target || 'ar-YE-u-nu-latn', options));
  };

  Date.prototype.toLocaleDateString = wrapDateProto(Date.prototype.toLocaleDateString);
  Date.prototype.toLocaleTimeString = wrapDateProto(Date.prototype.toLocaleTimeString);
  Date.prototype.toLocaleString = wrapDateProto(Date.prototype.toLocaleString);

  if (window.Intl && window.Intl.DateTimeFormat) {
    const OrigDTF = window.Intl.DateTimeFormat;
    const WrappedDTF = function (locales, options) {
      let target = locales;
      if (typeof target === 'string' && target.startsWith('ar') && target.indexOf('-u-nu-') === -1) {
        target = `${target}-u-nu-latn`;
      }
      const formatter = new OrigDTF(target || 'ar-YE-u-nu-latn', options);
      const origFormat = formatter.format.bind(formatter);
      formatter.format = (date) => toLatinDigits(origFormat(date));
      if (formatter.formatToParts) {
        const origParts = formatter.formatToParts.bind(formatter);
        formatter.formatToParts = (date) => origParts(date).map((p) => ({ type: p.type, value: toLatinDigits(p.value) }));
      }
      return formatter;
    };
    WrappedDTF.prototype = OrigDTF.prototype;
    WrappedDTF.supportedLocalesOf = OrigDTF.supportedLocalesOf;
    window.Intl.DateTimeFormat = WrappedDTF;
  }

  const enforceCalendar = (el) => {
    if (!el || !el.tagName) return;
    const type = el.getAttribute('type');
    if (el.tagName.toLowerCase() === 'input' && ['date', 'datetime-local', 'time', 'month'].includes(type)) {
      if (el.getAttribute('lang') !== 'en-GB') el.setAttribute('lang', 'en-GB');
      if (el.getAttribute('dir') !== 'ltr') el.setAttribute('dir', 'ltr');
    }
  };

  const selector = 'input[type="date"], input[type="datetime-local"], input[type="time"], input[type="month"]';
  if (document.readyState !== 'loading') {
    document.querySelectorAll(selector).forEach(enforceCalendar);
  } else {
    document.addEventListener('DOMContentLoaded', () => document.querySelectorAll(selector).forEach(enforceCalendar));
  }

  const observer = new MutationObserver((mutations) => {
    for (const m of mutations) {
      if (m.type !== 'childList') continue;
      for (const node of m.addedNodes) {
        if (node.nodeType === 1) {
          if (node.tagName.toLowerCase() === 'input') enforceCalendar(node);
          node.querySelectorAll?.(selector).forEach(enforceCalendar);
        }
      }
    }
  });
  observer.observe(document.documentElement, { childList: true, subtree: true });
}
