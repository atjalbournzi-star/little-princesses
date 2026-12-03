import React from 'react';

export function ProductCard({ product, onEdit, onDelete, onShowQr, currencyLabel = "YER" }) {
  const p = product || {};
  const rawCurr = String(p.currency || currencyLabel || '').toUpperCase();
  const curr = rawCurr.includes('SAR') ? 'SAR' : (rawCurr.includes('USD') || rawCurr.includes('$') ? 'USD' : 'YER');
  const seg = p.target_segment || 'kids';
  const segLabel = seg === 'women_adults' ? 'نسائي وكبار' : (seg === 'custom_free' ? 'تفصيل حر' : 'أطفال');
  const fMode = String(p.fulfillment_mode || 'CATALOG_MTO').toUpperCase();
  const fModeLabel = fMode === 'READY_STOCK' ? 'جاهز من المخزن' : (fMode === 'BOTH' ? 'جاهز + تفصيل' : 'تفصيل حسب الطلب');
  const fModeCls = fMode === 'READY_STOCK'
    ? 'bg-sky-50 dark:bg-sky-950/60 text-sky-700 dark:text-sky-300 border-sky-200 dark:border-sky-800/60'
    : 'bg-rose-50 dark:bg-pink-950/60 text-rose-700 dark:text-pink-300 border-rose-200 dark:border-pink-800/60';

  const pm = typeof p.price_matrix === 'string' ? (() => { try { return JSON.parse(p.price_matrix); } catch { return {}; } })() : (p.price_matrix || {});
  const tierPrices = Object.values(pm).map((v) => parseFloat(v)).filter((v) => !isNaN(v) && v > 0);
  const minP = tierPrices.length > 0 ? Math.min(...tierPrices) : (parseFloat(p.sell_price || p.base_price) || 0);
  const maxP = tierPrices.length > 0 ? Math.max(...tierPrices) : (parseFloat(p.sell_price || p.base_price) || 0);
  const priceDisplay = (minP === maxP || !maxP) ? minP.toLocaleString('en-US', { maximumFractionDigits: 0 }) : `${minP.toLocaleString('en-US', { maximumFractionDigits: 0 })} - ${maxP.toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
  const imgSrc = p.image_url || p.image || p.image_data || '';

  return (
    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs hover:border-rose-300 dark:hover:border-pink-700/70 hover:shadow-md transition-all flex flex-col justify-between overflow-hidden group select-none" dir="rtl">
      <div className="p-3.5 space-y-3 flex-1">
        <div className="flex items-start gap-3">
          <button type="button" onClick={() => onEdit && onEdit(p)} className="w-14 h-14 rounded-2xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-center shrink-0 overflow-hidden cursor-pointer">
            {imgSrc ? <img src={imgSrc} alt={p.name} className="w-full h-full object-cover object-top" /> : <svg className="w-6 h-6 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.6" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>}
          </button>
          <div className="min-w-0 flex-1 space-y-1">
            <div className="flex items-center justify-between gap-1.5">
              <h3 onClick={() => onEdit && onEdit(p)} className="text-[13px] font-extrabold text-slate-900 dark:text-white truncate cursor-pointer hover:text-rose-700 dark:hover:text-pink-300 transition" title={p.name}>{p.name}</h3>
              <span className="font-mono text-[10px] font-bold text-slate-500 dark:text-slate-400 shrink-0" dir="ltr">{p.sku || `#${p.id}`}</span>
            </div>
            <p className="text-[11px] font-semibold text-slate-500 dark:text-slate-400 truncate">
              {p.category || 'تصنيف عام'}{p.collection ? ` · ${p.collection}` : ''}
            </p>
            <div className="flex items-center gap-1.5 flex-wrap pt-0.5">
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${fModeCls}`}>{fModeLabel}</span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700">{segLabel}</span>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 bg-slate-50/90 dark:bg-slate-800/50 px-3 py-1.5 rounded-xl border border-slate-200/80 dark:border-slate-800 text-[11px]">
          <span className="text-slate-600 dark:text-slate-300 truncate" title={p.fabric_name}>{p.fabric_name || 'لم يحدد قماش'}</span>
          <span className="font-mono font-bold text-slate-800 dark:text-slate-200 shrink-0 tabular-nums">{(parseFloat(p.yards_used) || 0).toFixed(1)} م</span>
        </div>

        <div className="grid grid-cols-3 gap-1.5 text-center">
          <div className="bg-slate-50 dark:bg-slate-800/60 p-2 rounded-xl border border-slate-200/80 dark:border-slate-800">
            <span className="text-[9.5px] text-slate-500 dark:text-slate-400 block">التكلفة</span>
            <span dir="ltr" className="font-bold font-mono text-slate-900 dark:text-white block mt-0.5 text-[11px] tabular-nums">{(parseFloat(p.total_cost || p.cost_price) || 0).toLocaleString('en-US', { maximumFractionDigits: 2 })}</span>
          </div>
          <div className="bg-rose-50/70 dark:bg-pink-950/40 p-2 rounded-xl border border-rose-200/80 dark:border-pink-800/50">
            <span className="text-[9.5px] text-rose-700 dark:text-pink-300 block font-semibold">{tierPrices.length > 1 ? 'نطاق البيع' : 'سعر البيع'}</span>
            <span dir="ltr" className="font-extrabold font-mono text-rose-700 dark:text-pink-300 block mt-0.5 text-[11px] tabular-nums truncate" title={`${priceDisplay} ${curr}`}>{priceDisplay}</span>
          </div>
          <div className="bg-emerald-50/70 dark:bg-emerald-950/40 p-2 rounded-xl border border-emerald-200/80 dark:border-emerald-800/50">
            <span className="text-[9.5px] text-emerald-700 dark:text-emerald-300 block font-semibold">الربح</span>
            <span dir="ltr" className="font-bold font-mono text-emerald-700 dark:text-emerald-300 block mt-0.5 text-[11px] tabular-nums">+{(parseFloat(p.profit) || 0).toLocaleString('en-US', { maximumFractionDigits: 2 })}</span>
          </div>
        </div>
      </div>

      <div className="px-3.5 py-2.5 bg-slate-50/70 dark:bg-slate-950/50 border-t border-slate-200/80 dark:border-slate-800 flex items-center justify-between gap-2">
        <button type="button" onClick={() => onShowQr && onShowQr(p)} className="h-7 px-3 rounded-full bg-white hover:bg-slate-100 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 text-[10.5px] font-bold transition flex items-center gap-1 cursor-pointer">
          <span>تكت QR</span>
        </button>
        <div className="flex items-center gap-1.5">
          <button type="button" onClick={() => onEdit && onEdit(p)} className="h-7 px-3 rounded-full bg-rose-50 hover:bg-rose-100 dark:bg-pink-950/50 text-rose-700 dark:text-pink-300 border border-rose-200 dark:border-pink-800/60 text-[10.5px] font-bold transition cursor-pointer">تعديل</button>
          <button type="button" onClick={() => onDelete && onDelete(p.id)} className="h-7 px-2.5 rounded-full bg-white hover:bg-rose-50 dark:bg-slate-800 text-rose-600 dark:text-rose-400 border border-slate-200 dark:border-slate-700 text-[10.5px] font-bold transition cursor-pointer">حذف</button>
        </div>
      </div>
    </div>
  );
}
export default ProductCard;
