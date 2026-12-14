import React, { useEffect, useState } from 'react';
import { ORDER_STATUSES } from '../../../config/constants.js';
import { getCustomerName } from '../utils/orderUtils.js';
import DataTable from '../../../components/ui/DataTable';

// src/features/orders/components/OrdersTable.jsx

export function OrdersTable({
  orders = [],
  customers = [],
  currencyDisplay = "",
  handleUpdateStatus,
  handleEdit,
  handleDelete,
  onOpenDeliveryModal,
  onOpenCustomerMessage,
  onOpenPrintModal,
  onOpenAlterationModal,
  onViewOrderDetail,
  onReturnPosOrder,
  returningOrderId = null
}) {
  const getCustName = getCustomerName || ((c) => c?.name || '');
  const statuses = ORDER_STATUSES || [];
  const [menu, setMenu] = useState(null);

  useEffect(() => {
    if (!menu) return undefined;
    const close = () => setMenu(null);
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    window.addEventListener('mousedown', close);
    window.addEventListener('scroll', close, true);
    window.addEventListener('resize', close);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('mousedown', close);
      window.removeEventListener('scroll', close, true);
      window.removeEventListener('resize', close);
      window.removeEventListener('keydown', onKey);
    };
  }, [menu]);

  const openMenu = (e, row) => {
    e.stopPropagation();
    if (menu && menu.order.id === row.o.id) { setMenu(null); return; }
    const rect = e.currentTarget.getBoundingClientRect();
    const menuW = 208, menuH = 265;
    const left = Math.max(12, Math.min(rect.left, window.innerWidth - menuW - 12));
    const top = rect.bottom + menuH > window.innerHeight ? Math.max(12, rect.top - menuH - 6) : rect.bottom + 6;
    setMenu({ order: row.o, isPosOrder: row.isPosOrder, isPos: row.isPos, isReturned: row.isReturned, isReturning: row.isReturning, top, left });
  };

  const runAction = (fn) => { setMenu(null); if (fn) fn(); };

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 shadow-xs">
      <DataTable
        variant="comfortable"
        emptyMode="block"
        emptyMessage="لا توجد طلبات تطابق البحث "
        theadRowClassName="bg-slate-50 dark:bg-slate-900/80 text-slate-500 dark:text-slate-400 font-semibold border-b border-slate-200 dark:border-slate-800"
        thClassName="px-3.5 py-3 text-right whitespace-nowrap"
        tbodyClassName="divide-y divide-slate-200 dark:divide-slate-800/70 bg-white dark:bg-slate-950"
        rowClassName="hover:bg-slate-50 dark:hover:bg-slate-800/60 transition-colors"
        tdClassName="px-3.5 py-3 whitespace-nowrap"
        rows={(orders || []).map((o) => {
          const cust = (customers || []).find((c) => getCustName(c) === o.customer_name);
          const dispChild = (o.child_name && String(o.child_name).trim()) ? o.child_name : (cust?.measurements?.[0]?.child_name || '');
          const dispDate = o.delivery_date ? String(o.delivery_date).split('T')[0] : (cust?.measurements?.[0]?.event_date ? String(cust.measurements[0].event_date).split('T')[0] : '');
          const rem = Math.max(0, (parseFloat(o.total ?? o.total_amount) || 0) - (parseFloat(o.paid ?? o.paid_amount) || 0));
          const isPosOrder = String(o.order_no || o.id || '').toUpperCase().startsWith('POS-');
          const isPos = isPosOrder || o.status === 'جاهز للتسليم ';
          const stLow = String(o.status || '').toLowerCase(), pstLow = String(o.production_status || '').toLowerCase();
          const isReturned = pstLow === 'returned' || stLow === 'returned' || stLow.includes('مرتجع');
          const isReturning = returningOrderId && returningOrderId === (o.order_no || o.id);
          return { o, dispChild, dispDate, rem, isPosOrder, isPos, isReturned, isReturning };
        })}
        rowKey={({ o }) => o.id}
        columns={[
          { key: 'order_no', header: 'رقم الطلب', mono: true, cellClassName: 'text-[11.5px] text-rose-700 dark:text-rose-400 font-bold', render: ({ o }) => o.order_no || ('ORD-' + o.id) },
          { key: 'customer', header: 'العميل', cellClassName: 'font-bold text-slate-900 dark:text-slate-100', render: ({ o }) => o.customer_name || '' },
          { key: 'child', header: 'المستفيد / المواصفة', cellClassName: 'font-semibold text-purple-700 dark:text-purple-300', render: ({ dispChild }) => dispChild },
          { key: 'product', header: 'الصنف / الموديل', cellClassName: 'text-slate-900 dark:text-slate-100', render: ({ o }) => <><span>{o.product_name}</span> <span className="text-slate-500 dark:text-slate-400 text-[11px] font-mono">×{o.qty ?? o.quantity ?? 1}</span></> },
          { key: 'total', header: 'الإجمالي', mono: true, cellClassName: 'font-bold text-slate-900 dark:text-slate-100', render: ({ o }) => <span dir="ltr" className="inline-block font-mono">{(parseFloat(o.total ?? o.total_amount) || 0).toLocaleString('en-US')} {currencyDisplay}</span> },
          { key: 'rem', header: 'المتبقي', render: ({ rem }) => (rem === 0 ? <span className="text-cyan-700 dark:text-cyan-300 bg-cyan-50 dark:bg-cyan-950/50 border border-cyan-200 dark:border-cyan-800/50 px-2 py-0.5 rounded-md font-bold text-[10.5px]">مسدد </span> : <span dir="ltr" className="inline-block text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/50 px-2 py-0.5 rounded-md font-bold font-mono text-[10.5px]">{rem.toLocaleString('en-US')} {currencyDisplay}</span>) },
          { key: 'date', header: 'تاريخ التسليم', mono: true, cellClassName: 'text-slate-500 dark:text-slate-400', render: ({ dispDate }) => <span dir="ltr" className="inline-block font-mono">{dispDate}</span> },
          { key: 'status', header: 'الحالة', render: ({ o, isReturned }) => (
            <select value={o.status || 'قيد الخياطة '} disabled={isReturned} onChange={(e) => handleUpdateStatus && handleUpdateStatus(o.id, e.target.value)} className={`bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-slate-100 px-2 py-1 rounded-lg font-bold outline-none text-[11px] ${isReturned ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'}`}>
              {statuses.map((st) => <option key={st} value={st}>{st}</option>)}
              {o.status && !statuses.includes(o.status) && <option value={o.status}>{o.status}</option>}
            </select>
          ) },
          { key: 'actions', header: 'الإجراءات', render: (row) => {
            const { o, rem, isReturned } = row;
            const canDeliver = !isReturned && (o.status === 'جاهز للتسليم ' || o.status === 'جاهز للتسليم ' || o.status === 'جاهز للتسليم ' || o.status === 'READY' || rem > 0) && onOpenDeliveryModal;
            return (
              <div className="flex items-center gap-1 justify-center">
                {canDeliver && <button type="button" onClick={() => onOpenDeliveryModal(o)} title="تسليم الفستان وتحصيل المتبقي وقيد الخزينة" className="lp-brand-cta w-7 h-7 rounded-lg flex items-center justify-center cursor-pointer text-xs font-bold shadow-2xs"></button>}
                {onOpenPrintModal && <button type="button" onClick={() => onOpenPrintModal(o, 'thermal')} title="مركز الطباعة والفاتورة الحرارية 80mm" className="w-7 h-7 rounded-lg bg-white dark:bg-slate-800 hover:bg-rose-50 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700 transition flex items-center justify-center cursor-pointer text-xs"></button>}
                <button type="button" onClick={() => handleEdit && handleEdit(o)} title="تعديل الطلب" className="w-7 h-7 rounded-lg bg-white dark:bg-slate-800 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700 transition flex items-center justify-center cursor-pointer text-xs"></button>
                <button type="button" onClick={(e) => openMenu(e, row)} title="المزيد من الإجراءات" aria-label="المزيد من الإجراءات" className="w-7 h-7 rounded-lg bg-white dark:bg-slate-800 hover:bg-purple-50 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 hover:text-purple-700 border border-slate-200 dark:border-slate-700 transition flex items-center justify-center cursor-pointer font-black text-sm leading-none"></button>
              </div>
            );
          } },
        ]}
      />
      {menu && (
        <div onMouseDown={(e) => e.stopPropagation()} style={{ top: `${menu.top}px`, left: `${menu.left}px` }} className="fixed z-50 w-52 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 shadow-2xl py-1.5 text-right text-xs font-bold text-slate-700 dark:text-slate-200">
          {onViewOrderDetail && <button type="button" onClick={() => runAction(() => onViewOrderDetail(menu.order))} className="w-full px-3 py-2 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center justify-between cursor-pointer"><span>عرض تفاصيل الطلب</span><span></span></button>}
          {onOpenCustomerMessage && <button type="button" onClick={() => runAction(() => onOpenCustomerMessage(menu.order))} className="w-full px-3 py-2 hover:bg-purple-50 dark:hover:bg-slate-800 text-purple-700 dark:text-purple-300 flex items-center justify-between cursor-pointer"><span>{menu.isPos ? 'وثيقة ملكية الفستان' : 'كرت فستان الأميرة'}</span><span>{menu.isPos ? '' : ''}</span></button>}
          {onOpenPrintModal && <button type="button" onClick={() => runAction(() => onOpenPrintModal(menu.order, 'job_ticket'))} className="w-full px-3 py-2 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center justify-between cursor-pointer"><span>بطاقة أمر العمل للورشة</span><span></span></button>}
          {onOpenPrintModal && <button type="button" onClick={() => runAction(() => onOpenPrintModal(menu.order, 'hangtag'))} className="w-full px-3 py-2 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center justify-between cursor-pointer"><span>ملصق وباركود الصنف</span><span></span></button>}
          {onOpenAlterationModal && <button type="button" onClick={() => runAction(() => onOpenAlterationModal(menu.order))} className="w-full px-3 py-2 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center justify-between cursor-pointer"><span>طلب تعديل بروفة ومقاسات</span><span></span></button>}
          {menu.isPosOrder && !menu.isReturned && onReturnPosOrder && (
            <button type="button" disabled={!!menu.isReturning} onClick={() => runAction(() => onReturnPosOrder(menu.order))} className="w-full px-3 py-2 hover:bg-rose-50 dark:hover:bg-rose-950/40 text-rose-700 dark:text-rose-300 flex items-center justify-between cursor-pointer disabled:opacity-50"><span>{menu.isReturning ? 'جاري المرتجع...' : 'مرتجع مبيعات POS'}</span><span></span></button>
          )}
          <div className="my-1 border-t border-slate-100 dark:border-slate-800" />
          <button type="button" onClick={() => runAction(() => handleDelete && handleDelete(menu.order.id))} className="w-full px-3 py-2 hover:bg-rose-50 dark:hover:bg-rose-950/40 text-rose-600 dark:text-rose-400 flex items-center justify-between cursor-pointer"><span>حذف الطلب</span><span></span></button>
        </div>
      )}
    </div>
  );
}

export default OrdersTable;
