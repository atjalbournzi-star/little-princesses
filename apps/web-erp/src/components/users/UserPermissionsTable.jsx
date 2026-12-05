import React from 'react';
import DataTable from '../ui/DataTable.jsx';

/**
 * ============================================================================
 * UserPermissionsTable.jsx — Users & RBAC Permissions Table
 * Architecture: Modular Users Module | Little Princesses ERP
 * ============================================================================
 */

export function UserPermissionsTable({
  loading,
  filteredUsers,
  getRoleBadge,
  handleEdit,
  handleDelete
}) {
  return (
    <DataTable
      variant="comfortable"
      wrapperClassName="bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-2xs"
      theadClassName="bg-slate-50 border-b border-slate-200 text-slate-600 font-bold"
      theadRowClassName=""
      thClassName="p-3.5"
      tbodyClassName="divide-y divide-slate-100 font-medium"
      rowClassName="hover:bg-slate-50/80 transition-colors"
      tdClassName="p-3.5"
      isLoading={loading}
      loadingMessage="جاري تحميل المستخدمين... ⏳"
      emptyMessage="لا يوجد مستخدمين مطابقين للبحث"
      emptyClassName="p-8 text-center text-slate-400 font-bold"
      rows={filteredUsers}
      rowKey={(u, idx) => u.id || idx}
      columns={[
        { key: 'id', header: '#', mono: true, cellClassName: 'text-slate-400 font-bold' },
        { key: 'user', header: 'المستخدم والاسم', cellClassName: 'font-bold text-slate-900 flex items-center gap-2', render: (u) => (<><div className="w-7 h-7 rounded-lg bg-slate-100 border border-slate-200 text-slate-700 flex items-center justify-center text-xs font-bold">{u.username ? u.username.slice(0, 2).toUpperCase() : 'U'}</div><span>{u.full_name || u.username}</span></>) },
        { key: 'username', header: 'اسم الدخول', mono: true, cellClassName: 'text-slate-600 font-bold', render: (u) => `@${u.username}` },
        { key: 'role', header: 'الدور الوظيفي', render: (u) => getRoleBadge(u.role) },
        { key: 'active', header: 'الحالة', align: 'center', render: (u) => (u.is_active ? <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">نشط ✅</span> : <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800 border border-rose-200">معطّل ⛔</span>) },
        { key: 'actions', header: 'الإجراءات', align: 'center', render: (u) => (
          <div className="flex items-center justify-center gap-1.5">
            <button type="button" onClick={() => handleEdit(u)} className="p-1.5 rounded-lg bg-slate-100 hover:bg-cyan-50 hover:text-cyan-700 text-slate-600 border border-slate-200 transition cursor-pointer" title="تعديل">✏️</button>
            {u.username !== 'admin' && <button type="button" onClick={() => handleDelete(u)} className="p-1.5 rounded-lg bg-slate-100 hover:bg-rose-50 hover:text-rose-700 text-slate-600 border border-slate-200 transition cursor-pointer" title="حذف">🗑️</button>}
          </div>
        ) },
      ]}
    />
  );
}

export default UserPermissionsTable;
