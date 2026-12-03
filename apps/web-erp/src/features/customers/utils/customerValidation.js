// src/features/customers/utils/customerValidation.js
// أدوات التحقق من حقول معالج العميل وتطبيع الأرقام القياسية (0-9)

const EASTERN_ARABIC = '٠١٢٣٤٥٦٧٨٩';
const PERSIAN_DIGITS = '۰۱۲۳۴۵۶۷۸۹';

export function toLatinDigits(value) {
  if (value === undefined || value === null) return '';
  let str = String(value);
  for (let i = 0; i < 10; i += 1) {
    str = str.replaceAll(EASTERN_ARABIC[i], String(i)).replaceAll(PERSIAN_DIGITS[i], String(i));
  }
  return str;
}

export function normalizeIsoDate(value) {
  const clean = toLatinDigits(value).trim();
  if (!clean) return '';
  const match = clean.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/);
  if (!match) return clean.slice(0, 10);
  return `${match[1]}-${match[2].padStart(2, '0')}-${match[3].padStart(2, '0')}`;
}

export function validateCustomerStep1({ name, phone }) {
  const errors = {};
  if (!String(name || '').trim()) {
    errors.name = 'اسم العميل / المنشأة مطلوب';
  }
  if (!String(phone || '').trim()) {
    errors.phone = 'رقم الهاتف (واتساب) مطلوب';
  }
  const firstField = errors.name ? 'name' : (errors.phone ? 'phone' : null);
  return {
    valid: !firstField,
    errors,
    firstField,
    message: firstField ? errors[firstField] : '',
  };
}

export function validateMeasurementsStep2(measurements = []) {
  const list = Array.isArray(measurements) ? measurements : [];
  for (let i = 0; i < list.length; i += 1) {
    const m = list[i] || {};
    const childName = String(m.child_name || '').trim();
    const modelName = String(m.selected_model || m.model_name || '').trim();
    const errors = {};
    if (!childName) errors.child_name = 'يرجى إدخال اسم المستفيدة / صاحبة المقاس';
    if (!modelName) errors.selected_model = 'يرجى اختيار الموديل المطلوب من الكتالوج';
    const firstField = errors.child_name ? 'child_name' : (errors.selected_model ? 'selected_model' : null);
    if (firstField) {
      return {
        valid: false,
        index: i,
        errors,
        firstField,
        message: errors[firstField],
      };
    }
  }
  return { valid: true, index: -1, errors: {}, firstField: null, message: '' };
}

export function getMeasurementRangeViolations(currM, isCurrInch, targetMode, convertFn) {
  const list = [];
  const isAd = targetMode === 'women_adults';
  const RANGES = isAd
    ? { dress_length: ['طول الفستان', 60, 200], chest_circ: ['محيط الصدر', 60, 160], waist_circ: ['محيط الخصر', 50, 150], hips_circ: ['محيط الأوراك', 60, 180], shoulder_width: ['عرض الكتفين', 28, 60], sleeve_length: ['طول الكم', 20, 80], arm_circ: ['دوران الذراع', 18, 60], bust_drop: ['نزول الصدر', 15, 45] }
    : { dress_length: ['طول الفستان', 20, 160], chest_circ: ['محيط الصدر', 30, 115], waist_circ: ['محيط الخصر', 30, 110], shoulder_width: ['عرض الكتفين', 14, 52], chest_length: ['طول الصدر', 10, 50], skirt_length: ['طول التنورة', 15, 120], sleeve_length: ['طول الكم', 10, 75], armhole_circ: ['محيط الإبط', 14, 52], neck_circ: ['محيط الرقبة', 16, 46], total_height: ['الطول الكلي', 40, 180] };
  Object.entries(RANGES).forEach(([k, [lbl, min, max]]) => {
    const num = parseFloat(currM?.[k]);
    if (!isNaN(num) && num > 0) {
      const cm = isCurrInch ? (convertFn ? convertFn(num, 'إنش', 'سم') : (num * 2.54)) : num;
      if (cm < min || cm > max) list.push(lbl);
    }
  });
  return list;
}
