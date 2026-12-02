import React, { useState } from 'react';
import { MarketingContentPanel } from './MarketingContentPanel.jsx';

export function MarketingPlatforms({
  activeTab, platformsData = [], matrixData = [], contentData = [], webhookLogs = [],
  campaigns = [], products = [],
  handleTogglePlatform, handleSavePlatformAccount, handleAddPlatform,
  handleOAuthConnect, handleSaveContent, currLabel,
}) {
  const [accountDrafts, setAccountDrafts] = useState({});
  const [newPlatName, setNewPlatName] = useState('');
  const [newPlatType, setNewPlatType] = useState('social');
  const [newPlatAccount, setNewPlatAccount] = useState('');

  if (activeTab === 'platforms') {
    return (
      <div className="space-y-2 animate-fadeIn select-none">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!newPlatName.trim()) return;
            const ok = await handleAddPlatform?.({
              platform_name: newPlatName.trim(),
              platform_type: newPlatType,
              account_name: newPlatAccount.trim(),
              status: newPlatAccount.trim() ? 'connected' : 'disconnected',
            });
            if (ok) { setNewPlatName(''); setNewPlatAccount(''); }
          }}
          className="bg-white dark:bg-[#111C38] rounded-xl border border-slate-200 dark:border-slate-800 p-2.5 flex flex-wrap items-center gap-2"
        >
          <input value={newPlatName} onChange={(e) => setNewPlatName(e.target.value)} placeholder="اسم منصة جديدة (مثلاً Snapchat)" className="h-7 px-2.5 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] flex-1 min-w-[160px]" />
          <select value={newPlatType} onChange={(e) => setNewPlatType(e.target.value)} className="h-7 px-2 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px]">
            <option value="social">social</option>
            <option value="messaging">messaging</option>
            <option value="ads">ads</option>
          </select>
          <input value={newPlatAccount} onChange={(e) => setNewPlatAccount(e.target.value)} placeholder="اسم الحساب (@account)" className="h-7 px-2.5 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] min-w-[150px]" />
          <button type="submit" className="h-7 px-3 rounded-md bg-pink-600 hover:bg-pink-700 text-white text-[11px] font-bold cursor-pointer">+ إضافة منصة</button>
        </form>

        {platformsData.length === 0 ? (
          <div className="bg-white dark:bg-[#111C38] rounded-xl border border-slate-200 dark:border-slate-800 p-6 text-center text-[11px] text-slate-500">لا توجد منصات مسجلة بعد</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
            {platformsData.map((p) => {
              const draft = accountDrafts[p.platform_id] !== undefined ? accountDrafts[p.platform_id] : (p.account_name || '');
              return (
                <div key={p.platform_id} className="bg-white dark:bg-[#111C38] rounded-xl border border-slate-200 dark:border-slate-800 p-3 shadow-xs space-y-2 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-1.5">
                        <span className={`w-2 h-2 rounded-full ${p.status === 'connected' ? 'bg-emerald-500' : 'bg-slate-400'}`} />
                        <h4 className="font-bold text-slate-800 dark:text-white text-xs">{p.platform_name}</h4>
                        <span className="text-[10px] text-slate-400 font-mono">({p.platform_type})</span>
                      </div>
                      <span className={`text-[10px] font-bold px-1.5 py-0.2 rounded-md border ${p.status === 'connected' ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800' : 'bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 border-slate-200 dark:border-slate-700'}`}>
                        {p.status === 'connected' ? 'متصل' : 'غير متصل'}
                      </span>
                    </div>
                    <div className="space-y-1.5 text-[11px] text-slate-700 dark:text-slate-200 border-t border-slate-100 dark:border-slate-800/80 pt-2">
                      <div className="flex gap-1">
                        <input
                          value={draft}
                          onChange={(e) => setAccountDrafts({ ...accountDrafts, [p.platform_id]: e.target.value })}
                          placeholder="اسم الحساب (@brand)"
                          className="flex-1 h-6.5 px-2 rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-[#0F172A] text-[11px]"
                        />
                        <button type="button" onClick={() => handleSavePlatformAccount?.(p, draft)} className="h-6.5 px-2 rounded bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-[10px] font-bold cursor-pointer">حفظ</button>
                      </div>
                      <p><span className="font-bold text-slate-500 dark:text-slate-400">Webhook:</span> <span className={`font-bold ${p.webhook_status === 'active' ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-400'}`}>{p.webhook_status === 'active' ? 'نشط' : 'غير نشط'}</span></p>
                      <p><span className="font-bold text-slate-500 dark:text-slate-400">آخر مزامنة:</span> <span className="font-mono text-[10.5px]">{p.last_sync || 'لم تتم بعد'}</span></p>
                    </div>
                  </div>
                  <div className="flex gap-1.5 pt-2 border-t border-slate-100 dark:border-slate-800/80">
                    <button onClick={() => handleTogglePlatform(p, p.status, draft)}
                      className={`flex-1 h-6.5 rounded-md text-[11px] font-bold transition cursor-pointer ${p.status === 'connected' ? 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-800' : 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800'}`}>
                      {p.status === 'connected' ? 'تعطيل المنصة' : 'تفعيل المنصة'}
                    </button>
                    <button onClick={() => handleOAuthConnect(p.platform_name)}
                      className="h-6.5 px-3 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-800 dark:text-white rounded-md text-[11px] font-bold border border-slate-200 dark:border-slate-700/60 transition cursor-pointer">
                      OAuth
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  if (activeTab === 'matrix') {
    return (
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden animate-fadeIn select-none">
        <div className="h-7.5 px-3 bg-slate-50 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="font-bold text-[11px] text-slate-800 dark:text-slate-200">مصفوفة الإمكانيات الرسمية للمنصات (Capability Matrix)</h3>
        </div>
        <div className="overflow-x-auto custom-scrollbar">
          <table className="w-full text-[11px] text-center border-collapse">
            <thead>
              <tr className="h-7.5 bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                <th className="px-2.5 py-1 text-right">المنصة</th>
                {['منشورات', 'ريلز', 'ستوري', 'تعليقات', 'رسائل', 'تحليلات', 'إعلانات', 'Webhooks'].map((h) => <th key={h} className="px-2 py-1">{h}</th>)}
                <th className="px-2.5 py-1 text-right">ملاحظات</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]">
              {matrixData.length === 0 ? (
                <tr><td colSpan="10" className="px-3 py-6 text-center text-slate-500">لا توجد بيانات في مصفوفة القدرات</td></tr>
              ) : matrixData.map((row, idx) => (
                <tr key={idx} className="h-7.5 hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="px-2.5 py-1 text-right font-bold text-slate-800 dark:text-white">{row.platform}</td>
                  {['posts', 'reels', 'stories', 'comments', 'messages', 'insights', 'ads', 'webhooks'].map((cap) => (
                    <td key={cap} className="px-2 py-1">
                      {Number(row[cap]) === 1
                        ? <span className="inline-block bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 px-1.5 py-0.2 rounded text-[10px] font-bold">مدعوم</span>
                        : <span className="inline-block text-slate-400 text-[10px]">—</span>}
                    </td>
                  ))}
                  <td className="px-2.5 py-1 text-right text-[10px] text-slate-500 dark:text-slate-400">{row.notes || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (activeTab === 'content') {
    return (
      <MarketingContentPanel
        contentData={contentData} campaigns={campaigns} products={products}
        platformsData={platformsData} handleSaveContent={handleSaveContent} currLabel={currLabel}
      />
    );
  }

  if (activeTab === 'webhooks') {
    return (
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden animate-fadeIn select-none">
        <div className="h-7.5 px-3 bg-slate-50 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="font-bold text-[11px] text-slate-800 dark:text-slate-200">سجل طبقة الأحداث المباشرة (Webhook Events)</h3>
          <span className="text-[10px] font-mono font-bold bg-amber-500/10 text-amber-600 dark:text-amber-300 px-2 py-0.2 rounded-md border border-amber-200 dark:border-amber-800">POST /api/v1/social/webhook</span>
        </div>
        <div className="overflow-x-auto custom-scrollbar">
          <table className="w-full text-[11px] text-right font-mono">
            <thead>
              <tr className="h-7.5 bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                {['Event ID', 'المنصة', 'نوع الحدث', 'Idempotency', 'تاريخ الاستلام', 'الحالة'].map((h) => <th key={h} className="px-2.5 py-1">{h}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]">
              {webhookLogs.length === 0 ? (
                <tr><td colSpan="6" className="px-3 py-6 text-center text-slate-500 dark:text-slate-400 font-sans font-medium">لا توجد أحداث webhook مسجلة بعد</td></tr>
              ) : webhookLogs.map((log, idx) => (
                <tr key={log.event_id || idx} className="h-7.5 hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="px-2.5 py-1 text-slate-800 dark:text-white font-bold">{log.event_id}</td>
                  <td className="px-2.5 py-1 text-indigo-600 dark:text-indigo-400 font-bold">{log.platform}</td>
                  <td className="px-2.5 py-1 text-slate-700 dark:text-slate-300">{log.event_type}</td>
                  <td className="px-2.5 py-1 text-slate-400 text-[10px]">{log.idempotency_key}</td>
                  <td className="px-2.5 py-1 text-slate-500 dark:text-slate-400 tabular-nums">{log.received_at}</td>
                  <td className="px-2.5 py-1"><span className="text-[10px] font-bold px-1.5 py-0.2 rounded border bg-emerald-500/10 text-emerald-600 border-emerald-200">{log.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  return null;
}

export default MarketingPlatforms;
