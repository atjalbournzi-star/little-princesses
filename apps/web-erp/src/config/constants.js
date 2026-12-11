import { BrandService } from '../services/brandService.js';
import { CurrencyService } from '../services/currencyService.js';

export function getLocalTodayIso(d = new Date()) {
  const dt = d instanceof Date ? d : new Date(d);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')}`;
}
export function getLocalMonthIso(d = new Date()) {
  return getLocalTodayIso(d).slice(0, 7);
}
export const TODAY_DATE = new Date();
export const DAY_STR = String(TODAY_DATE.getDate()).padStart(2, '0');
export const MONTH_STR = String(TODAY_DATE.getMonth() + 1).padStart(2, '0');
export const YEAR_STR = TODAY_DATE.getFullYear();
export const TODAY_STR_ISO = getLocalTodayIso(TODAY_DATE);
export const TODAY_STR = TODAY_STR_ISO;
export const TODAY_STR_DISPLAY = `${DAY_STR}/${MONTH_STR}/${YEAR_STR}`;

export function toStandardDigits(val) {
  if (val === null || val === undefined) return '';
  return String(val).replace(/[٠-٩]/g, c => '0123456789'['٠١٢٣٤٥٦٧٨٩'.indexOf(c)]);
}

export const ARABIC_MONTHS = [
  "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
  "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"
];
export const ARABIC_DAYS = [
  "الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"
];

export function formatDateDisplay(dateStr) {
  if (!dateStr) return TODAY_STR_DISPLAY;
  if (dateStr instanceof Date) {
    const d = String(dateStr.getDate()).padStart(2, '0');
    const m = String(dateStr.getMonth() + 1).padStart(2, '0');
    const y = dateStr.getFullYear();
    return `${d}/${m}/${y}`;
  }
  let s = toStandardDigits(String(dateStr).trim());
  if (s.includes('T')) s = s.split('T')[0];
  if (s.includes(' ')) s = s.split(' ')[0];
  if (s.includes('/')) {
    const p = s.split('/');
    if (p.length === 3) {
      if (p[0].length === 4) {
        return `${p[2].padStart(2, '0')}/${p[1].padStart(2, '0')}/${p[0]}`;
      }
      return `${p[0].padStart(2, '0')}/${p[1].padStart(2, '0')}/${p[2]}`;
    }
    return s;
  }
  const parts = s.split('-');
  if (parts.length === 3) {
    return `${parts[2].padStart(2, '0')}/${parts[1].padStart(2, '0')}/${parts[0]}`;
  }
  return s;
}

export function formatDateArabic(dateStr, withDayName = false) {
  if (!dateStr) return '';
  let d = null;
  if (dateStr instanceof Date) {
    d = dateStr;
  } else {
    let s = toStandardDigits(String(dateStr).trim());
    if (s.includes('T')) s = s.split('T')[0];
    if (s.includes(' ')) s = s.split(' ')[0];
    if (s.includes('-')) {
      const p = s.split('-');
      if (p.length === 3) d = new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2]));
    } else if (s.includes('/')) {
      const p = s.split('/');
      if (p.length === 3) {
        if (p[0].length === 4) d = new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2]));
        else d = new Date(Number(p[2]), Number(p[1]) - 1, Number(p[0]));
      }
    }
  }
  if (!d || isNaN(d.getTime())) return formatDateDisplay(dateStr);
  const day = d.getDate();
  const month = ARABIC_MONTHS[d.getMonth()];
  const year = d.getFullYear();
  const dayName = ARABIC_DAYS[d.getDay()];
  return withDayName ? `${dayName}، ${day} ${month} ${year}` : `${day} ${month} ${year}`;
}

export const ORG_NAME = (typeof window !== 'undefined' && BrandService) 
  ? BrandService.getProfile().name 
  : "نظام الإدارة المتكامل الذكي | ERP Master";
export const ORG_SHORT_TITLE = (typeof window !== 'undefined' && BrandService) 
  ? BrandService.getProfile().shortName 
  : "ERP Master 🏢";

export const PLATFORMS = [
  "انستغرام (Instagram)", "فيسبوك (Facebook)", "واتساب (WhatsApp)",
  "تيك توك (TikTok)", "سناب شات (Snapchat)", "تليجرام (Telegram)", "مباشر / زيارة المحل"
];

export const CURRENCIES = ["YER ﷼", "SAR ﷼", "USD $"];

export const FABRIC_CATEGORIES = ["أقمشة سهرة", "أقمشة فاخرة", "أقمشة خفيفة", "أقمشة مدرسية", "دانتيل وإكسسوارات", "مستلزمات خياطة"];

export const PRODUCT_CATEGORIES = ["فساتين وبدلات خاصة", "فساتين سهرة", "فساتين زفاف", "فساتين خطوبة", "زي مدرسي للأطفال"];

export const FACTORY_STAGES = [
  "مرحلة القص والتحضير ✂️", "مرحلة الخياطة والتجميع 🪡",
  "مرحلة التطريز والتركيب والشك 🧵", "مرحلة الكي والتغليف 🎁", "جاهز للتسليم للعميل ✨"
];

// ── CANONICAL TAILORING ORDER STAGES & STATE MACHINE (Single Source of Truth) ──
export const TAILORING_STAGES = {
  DRAFT: "DRAFT",
  MEASURED: "MEASURED",
  CONFIRMED: "CONFIRMED",
  WAITING_MATERIAL: "WAITING_MATERIAL",
  CUTTING: "CUTTING",
  SEWING: "SEWING",
  FITTING: "FITTING",
  ALTERATION: "ALTERATION",
  FINISHING: "FINISHING",
  QUALITY_CHECK: "QUALITY_CHECK",
  READY: "READY",
  DELIVERED: "DELIVERED",
  CANCELLED: "CANCELLED"
};

export const STAGE_LABELS = {
  DRAFT: "مسودة 📝",
  MEASURED: "تم أخذ المقاسات 📐",
  CONFIRMED: "مؤكد ومحجوز 🏷️",
  WAITING_MATERIAL: "بانتظار توفر الأقمشة ⏳",
  CUTTING: "مرحلة القص ✂️",
  SEWING: "قيد الخياطة 🪡",
  FITTING: "جلسة تجربة وقياس 👗",
  ALTERATION: "تعديل مقاسات ورتوش 🪡",
  FINISHING: "مرحلة التشطيب والشك 👑",
  QUALITY_CHECK: "فحص الجودة والمطابقة 🔍",
  READY: "جاهز للتسليم 🎁",
  DELIVERED: "تم التسليم للعميل ✔️",
  CANCELLED: "ملغي ❌"
};

export const ORDER_STATUSES = Object.values(STAGE_LABELS);

export const EXPENSE_CATEGORIES = [
  "5111 - تكلفة الأقمشة والمواد المباعة",
  "5121 - أجور خياطة وتصنيع مباشرة",
  "5211 - مصاريف تشغيل وصيانة الورشة",
  "5221 - خسائر وفروقات عجز الجرد"
];

export const ACCOUNT_TYPES = ["أصول", "خصوم", "حقوق ملكية", "إيرادات", "تكلفة المبيعات", "مصروفات", "أخرى"];

export const PAY_METHODS = ["نقد (كاش)", "حوالة بنكية", "آجل (على الحساب)"];

export const INITIAL_ACCOUNTS = (typeof window !== 'undefined' && Array.isArray(window.INITIAL_ACCOUNTS))
  ? window.INITIAL_ACCOUNTS
  : [];


// ── Universal Numeric & Currency Formatting Helpers (Western Tabular Numerals) ──

export function formatNumber(val, decimals = 0) {
  if (val === null || val === undefined || val === '') return '0';
  if (typeof val === 'string' && /[٠-٩]/.test(val)) {
    val = toStandardDigits(val);
  }
  const num = Number(val);
  if (isNaN(num)) return '0';
  return num.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  });
}

export function formatCurrency(val, curr = null, decimals = undefined) {
  if (CurrencyService && typeof CurrencyService.format === 'function') {
    return CurrencyService.format(val, curr, decimals);
  }
  const formatted = formatNumber(val, decimals !== undefined ? decimals : 0);
  const symbol = (curr && (typeof curr === 'object' ? (curr.display || curr.symbol) : curr)) || 'YER ﷼';
  return `${formatted} ${symbol}`;
}

export function formatPercent(val, decimals = 1) {
  if (val === null || val === undefined || val === '') return '0%';
  const num = Number(val);
  if (isNaN(num)) return '0%';
  return `${num.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: decimals })}%`;
}
