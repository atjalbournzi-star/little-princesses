import React, { useState, useRef } from 'react';
import { OrderStandardSizePicker } from './OrderStandardSizePicker.jsx';
import { ImageCompressor } from '../../utils/imageCompressor.js';
import { InputSanitizers } from '../../utils/inputSanitizers.js';

// src/components/tailoring/OrderTailoringAxesBar.jsx
// شريط الحالات الأربع للتفصيل مع إخفاء التخصيص المتقدم (Progressive Disclosure) وربط كامل بمحاور الباك إند

const SCENARIOS = [
  { id: 'cat_custom', icon: '', title: 'كتالوج  مقاس خاص', im: 'CATALOG_MTO', ms: 'WORKSHOP_STOCK', sm: 'CUSTOM' },
  { id: 'cat_std', icon: '', title: 'كتالوج  مقاس قياسي', im: 'CATALOG_MTO', ms: 'WORKSHOP_STOCK', sm: 'STANDARD_SIZE' },
  { id: 'bespoke_stock', icon: '', title: 'تصميم خاص  خامة المعمل', im: 'CUSTOM_BESPOKE', ms: 'WORKSHOP_STOCK', sm: 'CUSTOM' },
  { id: 'bespoke_cmt', icon: '', title: 'تصميم خاص  قماش العميل', im: 'CUSTOM_BESPOKE', ms: 'CUSTOMER_CMT', sm: 'CUSTOM' },
];

export function OrderTailoringAxesBar({
  itemMode, setItemMode,
  materialSource, setMaterialSource,
  sizingMode, setSizingMode,
  customDesignTitle, setCustomDesignTitle,
  customDesignImage, setCustomDesignImage,
  custody, setCustody,
  sizeMatrixId, setSizeMatrixId,
  sizeAdjustments, setSizeAdjustments,
  showToast,
}) {
  const designImgRef = useRef(null);
  const cmtImgRef = useRef(null);
  const [imgInfo, setImgInfo] = useState('');
  const [cmtImgInfo, setCmtImgInfo] = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);

  const handleCompressUpload = async (file, onDone, setMeta) => {
    if (!file) return;
    try {
      if (ImageCompressor?.compressImageFile) {
        const res = await ImageCompressor.compressImageFile(file, { maxWidth: 800, maxKb: 80 });
        onDone(res.dataUrl);
        setMeta(`${res.sizeKb} KB (${res.width}px)`);
      } else {
        const reader = new FileReader();
        reader.onload = (ev) => onDone(ev.target.result);
        reader.readAsDataURL(file);
      }
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر ضغط الصورة', 'error');
    }
  };

  const SizePicker = OrderStandardSizePicker;
  const cmt = custody || { fabric_description: '', received_qty: '', unit: 'meter', condition_notes: '', reference_image: '' };
  const updateCmt = (k, v) => setCustody && setCustody({ ...cmt, [k]: v });

  const pillCls = (active) =>
    `no-lift h-7 px-3 rounded-full text-[11px] font-bold transition-all cursor-pointer border ${
      active ? 'lp-brand-active shadow-2xs' : 'lp-crm-btn-secondary'
    }`;

  const applyScenario = (sc) => {
    setItemMode(sc.im);
    setMaterialSource(sc.ms);
    setSizingMode(sc.sm);
  };

  const hasAdvancedOverride = materialSource === 'BUY_TO_ORDER' || sizingMode === 'DEFERRED' || (itemMode === 'CATALOG_MTO' && materialSource === 'CUSTOMER_CMT') || (itemMode === 'CUSTOM_BESPOKE' && sizingMode === 'STANDARD_SIZE');
  const inputCls = 'w-full h-9 px-3 rounded-xl border text-xs font-medium outline-none';

  return (
    <div className="lp-crm-section-box p-3 rounded-2xl border space-y-2.5 text-right" dir="rtl">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-extrabold" style={{ color: 'var(--lp-ws-text-muted)' }}>
          نوع طلب التفصيل
        </span>
        <button
          type="button"
          onClick={() => setShowAdvanced((v) => !v)}
          className="no-lift text-[11px] font-bold flex items-center gap-1.5 px-2.5 py-1 rounded-full border lp-crm-btn-secondary cursor-pointer"
        >
          <span>{showAdvanced ? 'إخفاء التخصيص المتقدم' : 'تخصيص متقدم (توريد مباشر / مقاس مؤجل)'}</span>
          {hasAdvancedOverride && !showAdvanced && (
            <span className="w-2 h-2 rounded-full" style={{ backgroundColor: 'var(--lp-ws-medallion-fg)' }} />
          )}
          <span className="text-[9px]">{showAdvanced ? '' : ''}</span>
        </button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2">
        {SCENARIOS.map((sc) => {
          const isActive = itemMode === sc.im && materialSource === sc.ms && sizingMode === sc.sm;
          return (
            <button
              key={sc.id}
              type="button"
              onClick={() => applyScenario(sc)}
              className={`no-lift px-3 py-2 rounded-full border text-right transition-all cursor-pointer flex items-center gap-2 ${
                isActive ? 'lp-brand-active shadow-xs' : 'lp-crm-btn-secondary'
              }`}
            >
              <span className="text-sm shrink-0">{sc.icon}</span>
              <span className="text-[11px] font-bold leading-snug truncate">{sc.title}</span>
            </button>
          );
        })}
      </div>

      {showAdvanced && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-2.5 pt-2.5 border-t erp-slide-down" style={{ borderColor: 'var(--lp-ws-border)' }}>
          <div>
            <span className="block text-[10.5px] font-bold mb-1" style={{ color: 'var(--lp-ws-text-muted)' }}>1. نمط البند</span>
            <div className="flex flex-wrap gap-1">
              <button type="button" onClick={() => setItemMode('CATALOG_MTO')} className={pillCls(itemMode === 'CATALOG_MTO')}>موديل كتالوج</button>
              <button type="button" onClick={() => setItemMode('CUSTOM_BESPOKE')} className={pillCls(itemMode === 'CUSTOM_BESPOKE')}>تصميم خاص</button>
            </div>
          </div>

          <div>
            <span className="block text-[10.5px] font-bold mb-1" style={{ color: 'var(--lp-ws-text-muted)' }}>2. مصدر القماش</span>
            <div className="flex flex-wrap gap-1">
              <button type="button" onClick={() => setMaterialSource('WORKSHOP_STOCK')} className={pillCls(materialSource === 'WORKSHOP_STOCK')}>مخزون الورشة</button>
              <button type="button" onClick={() => setMaterialSource('BUY_TO_ORDER')} className={pillCls(materialSource === 'BUY_TO_ORDER')}>توريد مباشر للطلب</button>
              <button type="button" onClick={() => setMaterialSource('CUSTOMER_CMT')} className={pillCls(materialSource === 'CUSTOMER_CMT')}>عهدة عميل</button>
            </div>
          </div>

          <div>
            <span className="block text-[10.5px] font-bold mb-1" style={{ color: 'var(--lp-ws-text-muted)' }}>3. نمط المقاس</span>
            <div className="flex flex-wrap gap-1">
              <button type="button" onClick={() => setSizingMode('CUSTOM')} className={pillCls(sizingMode === 'CUSTOM')}>مقاس خاص</button>
              <button type="button" onClick={() => setSizingMode('STANDARD_SIZE')} className={pillCls(sizingMode === 'STANDARD_SIZE')}>مقاس قياسي</button>
              <button type="button" onClick={() => setSizingMode('DEFERRED')} className={pillCls(sizingMode === 'DEFERRED')}>مؤجّل</button>
            </div>
          </div>
        </div>
      )}

      {itemMode === 'CUSTOM_BESPOKE' && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 p-2.5 rounded-xl border erp-slide-down" style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border-strong)' }}>
          <div className="sm:col-span-2">
            <label className="block text-[11px] font-bold mb-1" style={{ color: 'var(--lp-ws-text)' }}>عنوان / وصف التصميم الخاص *</label>
            <input
              type="text"
              value={customDesignTitle || ''}
              onChange={(e) => setCustomDesignTitle && setCustomDesignTitle(e.target.value)}
              placeholder="أدخل وصف التصميم المطلوب"
              className={inputCls}
              required
            />
          </div>
          <div className="flex items-end gap-2">
            <input ref={designImgRef} type="file" accept="image/*" className="hidden" onChange={(e) => handleCompressUpload(e.target.files?.[0], (v) => setCustomDesignImage && setCustomDesignImage(v), setImgInfo)} />
            <button type="button" onClick={() => designImgRef.current?.click()} className="lp-crm-btn-secondary no-lift h-9 px-3 rounded-xl border text-xs font-bold cursor-pointer flex-1">
              {customDesignImage ? `تغيير الصورة (${imgInfo || 'مضغوطة'})` : 'إرفاق صورة مرجعية'}
            </button>
            {customDesignImage && <img src={customDesignImage} alt="مرجع" className="w-9 h-9 rounded-lg object-cover border shrink-0" style={{ borderColor: 'var(--lp-ws-border)' }} />}
          </div>
        </div>
      )}

      {materialSource === 'CUSTOMER_CMT' && (
        <div className="p-2.5 rounded-xl border space-y-2 erp-slide-down" style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border-strong)' }}>
          <div className="text-[11px] font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>بيانات عهدة قماش العميل</div>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-2">
            <input type="text" placeholder="وصف القماش *" value={cmt.fabric_description || ''} onChange={(e) => updateCmt('fabric_description', e.target.value)} className={inputCls} required />
            <input type="number" step="0.1" min="0.1" inputMode="decimal" data-numeric="decimal" placeholder="الكمية المستلمة *" value={cmt.received_qty || ''} onChange={(e) => updateCmt('received_qty', InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} className={`${inputCls} font-mono text-center`} required />
            <select value={cmt.unit || 'meter'} onChange={(e) => updateCmt('unit', e.target.value)} className={inputCls}>
              <option value="meter">متر</option>
              <option value="yard">ياردة</option>
              <option value="piece">قطعة</option>
            </select>
            <div className="flex items-center gap-1.5">
              <input type="text" placeholder="ملاحظات الحالة" value={cmt.condition_notes || ''} onChange={(e) => updateCmt('condition_notes', e.target.value)} className={inputCls} />
              <input ref={cmtImgRef} type="file" accept="image/*" className="hidden" onChange={(e) => handleCompressUpload(e.target.files?.[0], (v) => updateCmt('reference_image', v), setCmtImgInfo)} />
              <button type="button" onClick={() => cmtImgRef.current?.click()} className="lp-crm-btn-secondary no-lift h-9 px-2.5 rounded-xl border text-[11px] font-bold shrink-0 cursor-pointer" title={cmtImgInfo || 'صورة اختيارية للعهدة'}>
                {cmt.reference_image ? 'صورة ' : 'صورة'}
              </button>
            </div>
          </div>
        </div>
      )}

      {sizingMode === 'STANDARD_SIZE' && SizePicker && (
        <div className="erp-slide-down">
          <SizePicker
            sizeMatrixId={sizeMatrixId}
            setSizeMatrixId={setSizeMatrixId}
            sizeAdjustments={sizeAdjustments}
            setSizeAdjustments={setSizeAdjustments}
          />
        </div>
      )}
    </div>
  );
}

export default OrderTailoringAxesBar;
