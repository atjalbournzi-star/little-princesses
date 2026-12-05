import React, { useState } from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import { fmtNum, toNum } from '../utils/marketingFormatters.js';

export function MarketingContentPanel({
  contentData = [], campaigns = [], products = [], platformsData = [],
  handleSaveContent, currLabel,
}) {
  const [cPlatform, setCPlatform] = useState(platformsData?.[0]?.platform_name || 'Instagram');
  const [contentType, setContentType] = useState('Reel');
  const [campaignId, setCampaignId] = useState('');
  const [productId, setProductId] = useState('');
  const [caption, setCaption] = useState('');
  const [views, setViews] = useState('');
  const [likes, setLikes] = useState('');
  const [comments, setComments] = useState('');
  const [shares, setShares] = useState('');
  const [saves, setSaves] = useState('');

  const inputCls = 'w-full h-6.5 px-2 rounded-md border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0F172A] text-[11px] font-medium text-slate-900 dark:text-slate-100 outline-none focus:border-pink-500';
  const labelCls = 'block text-[10px] font-bold text-slate-700 dark:text-slate-200 mb-0.5';

  const onSubmit = async (e) => {
    e.preventDefault();
    if (!caption.trim()) return;
    const prod = (products || []).find((p) => String(p.id) === String(productId));
    const ok = await handleSaveContent?.({
      platform: cPlatform, content_type: contentType, campaign_id: campaignId || null,
      product_id: productId || null, product_name_snapshot: prod ? (prod.name || prod.model_name) : null,
      caption: caption.trim(), views: toNum(views, 0), reach: toNum(views, 0),
      likes: toNum(likes, 0), comments: toNum(comments, 0), shares: toNum(shares, 0), saves: toNum(saves, 0),
    });
    if (ok) {
      setCaption(''); setViews(''); setLikes(''); setComments(''); setShares(''); setSaves('');
    }
  };

  const contentRows = contentData.map((cnt) => {
    const mh = cnt.metrics_history || [];
    return {
      cnt,
      reach: mh.reduce((a, b) => a + toNum(b.reach || b.views, 0), 0),
      eng: mh.reduce((a, b) => a + toNum(b.likes, 0) + toNum(b.comments, 0) + toNum(b.shares, 0) + toNum(b.saves, 0), 0),
      rev: mh.reduce((a, b) => a + toNum(b.revenue, 0), 0),
    };
  });

  return (
    <div className="space-y-1.5 animate-fadeIn select-none">
      <form onSubmit={onSubmit} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 p-2.5 shadow-xs space-y-2">
        <h3 className="font-bold text-[11px] text-slate-800 dark:text-white border-b border-slate-200 dark:border-slate-800 pb-1">
          إدخال منشور / ريلز يدوياً وربطه بحملة ومنتج
        </h3>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          <div>
            <label className={labelCls}>المنصة</label>
            <select value={cPlatform} onChange={(e) => setCPlatform(e.target.value)} className={inputCls}>
              {(platformsData.length ? platformsData : [{ platform_name: 'Instagram' }, { platform_name: 'Facebook' }, { platform_name: 'TikTok' }]).map((p) => (
                <option key={p.platform_name} value={p.platform_name}>{p.platform_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className={labelCls}>نوع المحتوى</label>
            <select value={contentType} onChange={(e) => setContentType(e.target.value)} className={inputCls}>
              {['Reel', 'Post', 'Story', 'Video'].map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className={labelCls}>الحملة المرتبطة</label>
            <select value={campaignId} onChange={(e) => setCampaignId(e.target.value)} className={inputCls}>
              <option value="">— بدون حملة —</option>
              {(campaigns || []).map((c) => <option key={c.campaign_id} value={c.campaign_id}>{c.campaign_name}</option>)}
            </select>
          </div>
          <div>
            <label className={labelCls}>المنتج المرتبط</label>
            <select value={productId} onChange={(e) => setProductId(e.target.value)} className={inputCls}>
              <option value="">— بدون منتج —</option>
              {(products || []).map((p) => <option key={p.id} value={p.id}>{p.name || p.model_name}</option>)}
            </select>
          </div>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-6 gap-2">
          <div className="col-span-2">
            <label className={labelCls}>وصف / كابشن المنشور *</label>
            <input value={caption} onChange={(e) => setCaption(e.target.value)} className={inputCls} required />
          </div>
          {[
            ['المشاهدات', views, setViews], ['الإعجابات', likes, setLikes],
            ['التعليقات', comments, setComments], ['المشاركات / الحفظ', shares, setShares],
          ].map(([lbl, val, setter]) => (
            <div key={lbl}>
              <label className={labelCls}>{lbl}</label>
              <input type="number" min="0" value={val} onChange={(e) => setter(e.target.value)} className={inputCls} placeholder="0" />
            </div>
          ))}
        </div>
        <button type="submit" className="h-7 px-4 rounded-lg bg-pink-600 hover:bg-pink-700 text-white text-[11px] font-bold cursor-pointer">
          حفظ المحتوى والمؤشرات
        </button>
      </form>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden">
        <div className="h-7.5 px-3 bg-slate-50 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="font-bold text-[11px] text-slate-800 dark:text-slate-200">المحتوى المنشور ومقاييس التفاعل ({contentData.length})</h3>
        </div>
        <DataTable
          variant="compact"
          wrapperClassName="overflow-x-auto custom-scrollbar"
          theadRowClassName="h-7.5 bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800"
          rowClassName="h-7.5 hover:bg-slate-50 dark:hover:bg-slate-800/40"
          emptyMessage="لا يوجد محتوى مسجل حالياً"
          emptyClassName="px-3 py-6 text-center text-slate-500 dark:text-slate-400"
          rows={contentRows}
          rowKey={({ cnt }, i) => cnt.content_id || i}
          columns={[
            { key: 'caption', header: 'المحتوى / الكابشن', cellClassName: 'font-bold text-slate-800 dark:text-white', render: ({ cnt }) => cnt.caption || '—' },
            { key: 'platform', header: 'المنصة والنوع', render: ({ cnt }) => <><span className="text-[10px] font-bold text-pink-600">{cnt.platform}</span> ({cnt.content_type})</> },
            { key: 'linked', header: 'الحملة / المنتج', cellClassName: 'text-slate-700 dark:text-slate-300', render: ({ cnt }) => cnt.campaign_name || cnt.product_name || '—' },
            { key: 'reach', header: 'المشاهدات والوصول', mono: true, cellClassName: 'text-indigo-600 dark:text-indigo-400', render: ({ reach }) => fmtNum(reach) },
            { key: 'eng', header: 'التفاعل', mono: true, cellClassName: 'text-pink-600 dark:text-pink-400', render: ({ eng }) => fmtNum(eng) },
            { key: 'rev', header: 'المبيعات', mono: true, cellClassName: 'font-bold text-emerald-600 dark:text-emerald-400', render: ({ rev }) => `${fmtNum(rev)} ${currLabel}` },
          ]}
        />
      </div>
    </div>
  );
}

export default MarketingContentPanel;
