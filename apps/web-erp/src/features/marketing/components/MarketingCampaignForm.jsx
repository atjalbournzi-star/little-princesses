import React, { useState } from 'react';
import { fmtNum, fmtDec } from '../utils/marketingFormatters.js';

export function MarketingCampaignForm({
  products = [], accounts = [], platformsData = [], loading,
  campaignName, setCampaignName, platform, setPlatform,
  modelName, setModelName, paymentAccount, setPaymentAccount,
  objective, setObjective, budget, setBudget,
  actualSpend, setActualSpend, status, setStatus, startDate, setStartDate,
  handleSubmitCampaign, handleUpdateCampaign, filteredCampaigns = [], search, setSearch,
}) {
  const [editingId, setEditingId] = useState(null);
  const [editBudget, setEditBudget] = useState('');
  const [editSpend, setEditSpend] = useState('');
  const [showCreateForm, setShowCreateForm] = useState(false);
  const activeCount = filteredCampaigns.filter((c) => c.status === 'نشط').length;
  const totalBudget = filteredCampaigns.reduce((s, c) => s + Number(c.budget || 0), 0);
  const totalSpend = filteredCampaigns.reduce((s, c) => s + Number(c.actual_spend || 0), 0);

  const inputCls = 'w-full h-8 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] font-medium text-slate-900 dark:text-slate-100 outline-none focus:border-rose-400 transition';
  const labelCls = 'block text-[11px] font-bold text-slate-700 dark:text-slate-200 mb-1';
  const platOptions = (platformsData || []).length > 0
    ? platformsData.map((p) => p.platform_name)
    : ['Instagram', 'Facebook', 'WhatsApp Business', 'TikTok'];

  const statusColor = (s) => ({
    'نشط': 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800',
    'متوقف': 'bg-rose-500/10 text-rose-600 dark:text-rose-300 border-rose-200 dark:border-rose-800',
    'مكتمل': 'bg-sky-500/10 text-sky-600 dark:text-sky-300 border-sky-200 dark:border-sky-800',
  }[s] || 'bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 border-slate-200 dark:border-slate-700');

  return (
    <div className="space-y-2.5 animate-fadeIn select-none">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
        {[{ l: "إجمالي الحملات", v: fmtNum(filteredCampaigns.length), c: "text-slate-900 dark:text-white" }, { l: "حملات نشطة", v: fmtNum(activeCount), c: "text-emerald-600 dark:text-emerald-400" }, { l: "إجمالي الميزانية", v: fmtNum(totalBudget), c: "text-rose-700 dark:text-pink-300" }, { l: "الإنفاق الفعلي", v: fmtNum(totalSpend), c: "text-amber-600 dark:text-amber-400" }].map((k) => (<div key={k.l} className="py-2 px-3 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-center justify-between whitespace-nowrap"><span className="text-[11px] font-medium text-slate-600 dark:text-slate-300">{k.l}</span><span dir="ltr" className={`text-[12px] font-extrabold font-mono tabular-nums ${k.c}`}>{k.v}</span></div>))}
      </div>
      {showCreateForm && (
      <form onSubmit={handleSubmitCampaign} className="rounded-2xl border border-rose-200/80 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs overflow-hidden">
        <div className="min-h-[40px] py-2 px-4 bg-rose-50/40 dark:bg-slate-950/60 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h2 className="text-slate-800 dark:text-white font-bold text-[11px]">إنشاء حملة إعلانية ربطاً بالمنتجات والحسابات المالية</h2>
        </div>
        <div className="p-2.5 space-y-2">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
            <div>
              <label className={labelCls}>اسم الحملة <span className="text-rose-500">*</span></label>
              <input value={campaignName} onChange={(e) => setCampaignName(e.target.value)} className={inputCls} />
            </div>
            <div>
              <label className={labelCls}>المنصة المستهدفة</label>
              <select value={platform} onChange={(e) => setPlatform(e.target.value)} className={inputCls}>
                {platOptions.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
            <div>
              <label className={labelCls}>المنتج / الموديل المرتبط</label>
              <select value={modelName} onChange={(e) => setModelName(e.target.value)} className={inputCls}>
                <option value="">اختر المنتج...</option>
                {(products || []).map((p) => <option key={p.id} value={p.name || p.model_name}>{p.name || p.model_name}</option>)}
              </select>
            </div>
            <div>
              <label className={labelCls}>حساب دفع الإعلان (ERP Account)</label>
              <select value={paymentAccount} onChange={(e) => setPaymentAccount(e.target.value)} className={inputCls}>
                <option value="">— اختر حساب الدفع —</option>
                {(accounts || []).map((a) => {
                  const code = a.code || a.acc_code || a.id;
                  const rawName = a.name || a.account_name || a.acc_name || '';
                  const name = (rawName && !rawName.includes('???')) ? rawName : (a.name_en || code);
                  return <option key={code} value={code}>{code} - {name}</option>;
                })}
              </select>
            </div>
            <div>
              <label className={labelCls}>الهدف الإعلاني</label>
              <select value={objective} onChange={(e) => setObjective(e.target.value)} className={inputCls}>
                {['مبيعات مباشرة', 'زيادة الوعي', 'تفاعل ورسائل', 'جمع بيانات عملاء'].map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
            <div>
              <label className={labelCls}>الميزانية المخصصة <span className="text-rose-500">*</span></label>
              <input type="number" min="0" step="any" value={budget} onChange={(e) => setBudget(e.target.value)} className={inputCls} placeholder="0.00" />
            </div>
            <div>
              <label className={labelCls}>الإنفاق الفعلي</label>
              <input type="number" min="0" step="any" value={actualSpend} onChange={(e) => setActualSpend(e.target.value)} className={inputCls} placeholder="0.00" />
            </div>
            <div>
              <label className={labelCls}>تاريخ البدء / الحالة</label>
              <div className="flex gap-1">
                <input type="date" lang="en-GB" dir="ltr" value={startDate} onChange={(e) => setStartDate(e.target.value)} className={inputCls} />
                <select value={status} onChange={(e) => setStatus(e.target.value)} className={inputCls}>
                  {['نشط', 'متوقف', 'مكتمل'].map((p) => <option key={p} value={p}>{p}</option>)}
                </select>
              </div>
            </div>
          </div>
          <div className="flex items-center justify-end gap-2 pt-1"><button type="button" onClick={() => setShowCreateForm(false)} className="h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-[11px] font-bold text-slate-700 dark:text-slate-200 cursor-pointer">إغلاق</button><button type="submit" disabled={loading} className="lp-brand-cta h-8 px-5 rounded-full font-bold text-[11px] transition-all shadow-xs disabled:opacity-60 flex items-center justify-center gap-1.5 cursor-pointer">
            <span>{loading ? 'جاري الحفظ...' : 'إطلاق وحفظ الحملة الإعلانية'}</span>
          </button></div>
        </div>
      </form>
      )}

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs overflow-hidden">
        <div className="py-2.5 px-4 bg-slate-50/70 dark:bg-slate-950/60 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-bold text-[11px] text-slate-800 dark:text-slate-200">سجل الحملات الإعلانية المسجلة ({filteredCampaigns.length})</h3>
          <div className="flex items-center gap-2"><input value={search} onChange={(e) => setSearch(e.target.value)} className="h-8 px-3 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-[11px] w-52 outline-none focus:border-rose-400" placeholder="بحث باسم الحملة أو المنصة..." />
          <button type="button" onClick={() => setShowCreateForm((v) => !v)} className="lp-brand-cta h-8 px-3.5 rounded-full text-[11px] font-bold flex items-center gap-1 cursor-pointer shrink-0">{showCreateForm ? "إخفاء النموذج" : "+ حملة جديدة"}</button></div>
        </div>
        <div className="overflow-x-auto custom-scrollbar">
          {filteredCampaigns.length === 0 ? (
            <div className="text-center py-6 text-slate-500 dark:text-slate-400 text-[11px] font-bold">لا توجد حملات مسجلة بعد 🚀</div>
          ) : (
            <table className="w-full text-[11px] text-right">
              <thead>
                <tr className="h-7.5 bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                  {['معرف الحملة', 'اسم الحملة', 'المنصة', 'المنتج', 'الميزانية / الإنفاق', 'الطلبات / ROAS', 'الحالة', 'إجراء'].map((h) => (
                    <th key={h} className="px-2.5 py-1 whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]">
                {filteredCampaigns.map((c, i) => {
                  const isEd = editingId === c.campaign_id;
                  const nextSt = c.status === 'نشط' ? 'متوقف' : 'نشط';
                  return (
                    <tr key={c.campaign_id || i} className="h-7.5 hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="px-2.5 py-1 font-mono text-[10.5px] text-slate-500">{c.campaign_id}</td>
                      <td className="px-2.5 py-1 font-bold text-slate-800 dark:text-white whitespace-nowrap">{c.campaign_name}</td>
                      <td className="px-2.5 py-1 text-slate-700 dark:text-slate-300">{c.platform}</td>
                      <td className="px-2.5 py-1 text-slate-700 dark:text-slate-300">{c.product_name || 'عام'}</td>
                      <td className="px-2.5 py-1 font-mono whitespace-nowrap tabular-nums">
                        {isEd ? (
                          <div className="flex gap-1">
                            <input type="number" value={editBudget} onChange={(e) => setEditBudget(e.target.value)} className="w-16 h-6 px-1 rounded border text-[10px]" placeholder="الميزانية" />
                            <input type="number" value={editSpend} onChange={(e) => setEditSpend(e.target.value)} className="w-16 h-6 px-1 rounded border text-[10px]" placeholder="الإنفاق" />
                          </div>
                        ) : (
                          <span><strong className="text-pink-600">{fmtNum(c.budget)}</strong> / <span className="text-slate-500">{fmtNum(c.actual_spend)}</span></span>
                        )}
                      </td>
                      <td className="px-2.5 py-1 font-mono whitespace-nowrap">{fmtNum(c.sales_count)} / <strong className="text-sky-600">{fmtDec(c.roas)}x</strong></td>
                      <td className="px-2.5 py-1"><span className={`text-[10px] font-bold px-1.5 py-0.2 rounded-md border ${statusColor(c.status)}`}>{c.status || 'نشط'}</span></td>
                      <td className="px-2.5 py-1 whitespace-nowrap flex gap-1">
                        {isEd ? (
                          <button type="button" onClick={async () => { await handleUpdateCampaign?.(c.campaign_id, { budget: editBudget, actual_spend: editSpend }); setEditingId(null); }} className="h-5.5 px-2 rounded bg-emerald-600 text-white text-[10px] font-bold cursor-pointer">حفظ</button>
                        ) : (
                          <button type="button" onClick={() => { setEditingId(c.campaign_id); setEditBudget(String(c.budget || 0)); setEditSpend(String(c.actual_spend || 0)); }} className="h-5.5 px-2 rounded bg-slate-100 dark:bg-slate-800 text-[10px] font-bold cursor-pointer">تعديل</button>
                        )}
                        <button type="button" onClick={() => handleUpdateCampaign?.(c.campaign_id, { status: nextSt })} className="h-5.5 px-2 rounded bg-amber-500/10 text-amber-600 text-[10px] font-bold cursor-pointer">
                          {c.status === 'نشط' ? 'إيقاف' : 'تفعيل'}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}

export default MarketingCampaignForm;
