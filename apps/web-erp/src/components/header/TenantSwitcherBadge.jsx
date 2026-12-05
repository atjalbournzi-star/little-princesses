import React from 'react';
import { Icons } from '../Icons.jsx';
import { tenantAPI } from '../../services/api/authApi.js';
import { getActiveTenantInfo } from '../../services/api/apiCore.js';
import AppModal from '../ui/AppModal';
import { resolveRoleFlags } from '../../config/rbac.js';

export function TenantSwitcherBadge({
  userRole,
  activeTenant: externalTenant,
  tenants: externalTenants,
  variant = 'sidebar',
  dropdownAlign = 'right',
}) {
  const isPlatformAdmin = resolveRoleFlags(userRole).isPlatformSuperAdmin;
  const hasExtTenant = Boolean(externalTenant);
  const hasExtList = Array.isArray(externalTenants);

  const [localTenant, setLocalTenant] = React.useState(() => getActiveTenantInfo());
  const [localTenants, setLocalTenants] = React.useState([]);
  const [open, setOpen] = React.useState(false);
  const [showModal, setShowModal] = React.useState(false);
  const [newName, setNewName] = React.useState('');
  const [newSub, setNewSub] = React.useState('');
  const [adminUser, setAdminUser] = React.useState('admin');
  const [adminPwd, setAdminPwd] = React.useState('');
  const [submitting, setSubmitting] = React.useState(false);
  const [modalError, setModalError] = React.useState('');
  const wrapRef = React.useRef(null);

  const activeTenant = hasExtTenant ? externalTenant : localTenant;
  const tenants = hasExtList ? externalTenants : localTenants;

  React.useEffect(() => {
    if (hasExtTenant && hasExtList) return undefined;
    let mounted = true;
    const load = async () => {
      try {
        const curr = await tenantAPI.getCurrentTenant();
        if (mounted && curr) setLocalTenant(curr);
        if (isPlatformAdmin) {
          const list = await tenantAPI.getTenants();
          if (mounted && Array.isArray(list)) setLocalTenants(list);
        } else if (mounted && curr) {
          setLocalTenants([curr]);
        }
      } catch (e) {}
    };
    load();
    return () => { mounted = false; };
  }, [hasExtTenant, hasExtList, isPlatformAdmin]);

  React.useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [open]);

  const handleProvision = async () => {
    setModalError('');
    if (!newName.trim() || !newSub.trim() || adminPwd.trim().length < 8) {
      setModalError('يرجى إدخال اسم المشغل ورمز الشركة وكلمة مرور (8 أحرف على الأقل)');
      return;
    }
    setSubmitting(true);
    try {
      const res = await tenantAPI.createTenant({
        name: newName.trim(),
        subdomain: newSub.trim(),
        plan: 'Enterprise',
        admin_username: adminUser.trim() || 'admin',
        admin_password: adminPwd.trim(),
      });
      if (res && res.success) {
        setShowModal(false);
        setNewName('');
        setNewSub('');
        setAdminPwd('');
        window.location.reload();
      } else {
        setModalError(res?.error || res?.message || 'تعذر تأسيس المستأجر الجديد');
      }
    } catch (e) {
      setModalError(String(e?.message || e));
    } finally {
      setSubmitting(false);
    }
  };

  const label = activeTenant?.name || activeTenant?.subdomain || 'TENANT-01';
  const btnCls = variant === 'radial'
    ? `lp-radial-pill-btn lp-suite-pill no-lift h-8 px-2.5 rounded-full text-xs font-bold flex items-center gap-1.5 shrink-0 transition-all ${isPlatformAdmin ? 'cursor-pointer' : 'cursor-default'}`
    : `flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-gradient-to-r from-[#F2E7F3] to-[#FCE8F2] dark:from-slate-800/90 dark:to-slate-800/60 border border-[#E5CEE7] dark:border-slate-700 text-[#8F2A87] dark:text-purple-300 text-xs font-bold transition-all shadow-2xs ${isPlatformAdmin ? 'hover:border-[#B0005A] dark:hover:border-purple-500 cursor-pointer' : 'cursor-default'}`;
  const alignCls = dropdownAlign === 'left' ? 'left-0' : 'right-0';

  return (
    <div ref={wrapRef} className={`relative shrink-0 ${variant === 'sidebar' ? 'mr-2' : ''}`}>
      <button
        type="button"
        onClick={() => isPlatformAdmin && setOpen((v) => !v)}
        data-testid="tenant-switcher-btn"
        className={btnCls}
        title={isPlatformAdmin ? 'إدارة المستأجرين (Platform Super Admin)' : label}
      >
        <span>🏢</span>
        <span className="max-w-[130px] truncate">{label}</span>
        {isPlatformAdmin && <Icons.ChevronDown className="w-3.5 h-3.5 opacity-85" />}
      </button>

      {isPlatformAdmin && open && (
        <div className={`absolute ${alignCls} mt-2 w-72 bg-white border border-[#E8E5EA] rounded-2xl shadow-xl p-2 z-50 animate-fadeIn space-y-1 text-[#25232A]`}>
          <div className="px-3 py-2 border-b border-[#E8E5EA] flex items-center justify-between">
            <span className="text-xs font-bold text-[#25232A]">المشاغل والمستأجرون (Platform)</span>
            <span className="text-[10px] font-mono bg-[#E2F5F7] text-[#007F8C] px-1.5 py-0.5 rounded font-bold">{tenants.length}</span>
          </div>
          <div className="max-h-48 overflow-y-auto py-1 space-y-1">
            {tenants.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={async () => {
                  setOpen(false);
                  if (t.id === activeTenant?.id) return;
                  await tenantAPI.switchTenant(t);
                  window.location.reload();
                }}
                className={`w-full text-right px-3 py-2 rounded-xl text-xs flex items-center justify-between transition cursor-pointer ${
                  activeTenant?.id === t.id ? 'bg-[#FCE8F2] text-[#B0005A] font-bold border border-[#F2A4CB]' : 'text-[#25232A] hover:bg-[#FAFAFB]'
                }`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span>🏢</span>
                  <div className="flex flex-col min-w-0">
                    <span className="leading-tight truncate">{t.name}</span>
                    <span className="text-[10px] opacity-70 font-mono truncate">{t.subdomain || t.id}</span>
                  </div>
                </div>
                {activeTenant?.id === t.id && (
                  <span className="text-[10px] font-bold bg-[#B0005A] text-white px-1.5 py-0.5 rounded-full shrink-0">النشط</span>
                )}
              </button>
            ))}
          </div>
          <div className="border-t border-[#E8E5EA] pt-1">
            <button
              type="button"
              onClick={() => { setOpen(false); setModalError(''); setShowModal(true); }}
              className="w-full text-right px-3 py-2 rounded-xl text-xs font-bold text-[#007F8C] hover:bg-[#E2F5F7] flex items-center gap-2 transition cursor-pointer"
            >
              <Icons.Plus className="w-4 h-4" />
              <span>تأسيس مشغل / شركة جديدة (+ Tenant)</span>
            </button>
          </div>
        </div>
      )}

      {isPlatformAdmin && showModal && (
        <AppModal
          isOpen
          portal
          onClose={() => setShowModal(false)}
          variant="card"
          size="md"
          backdropClassName="bg-black/40 p-4"
          panelClassName="bg-white dark:bg-white rounded-2xl p-6 shadow-2xl space-y-4 border-[#E8E5EA]"
          headerClassName="border-[#E8E5EA] pb-3"
          titleClassName="text-base text-[#25232A] flex items-center gap-2"
          title={<><span>🏢</span><span>تأسيس مستأجر جديد (Atomic Provisioning)</span></>}
          closeBtnClassName="text-[#6F6B75] hover:text-[#25232A] p-1 rounded-lg hover:bg-[#FAFAFB] cursor-pointer"
          closeIcon={<Icons.X className="w-5 h-5" />}
        >
          <div className="space-y-3 text-xs">
            {modalError && <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 font-bold">{modalError}</div>}
            <div>
              <label className="block text-xs font-bold text-[#25232A] mb-1">اسم المشغل / الشركة *</label>
              <input type="text" value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="مثال: مشغل الأناقة" className="w-full h-9 px-3 border border-[#E8E5EA] rounded-xl text-xs outline-none focus:border-[#B0005A]" />
            </div>
            <div>
              <label className="block text-xs font-bold text-[#25232A] mb-1">رمز الشركة الفريد (Subdomain) *</label>
              <input type="text" value={newSub} onChange={(e) => setNewSub(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ''))} placeholder="atelier-elegance" className="w-full h-9 px-3 border border-[#E8E5EA] rounded-xl text-xs font-mono outline-none focus:border-[#B0005A]" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-bold text-[#25232A] mb-1">مستخدم المدير *</label>
                <input type="text" value={adminUser} onChange={(e) => setAdminUser(e.target.value)} className="w-full h-9 px-3 border border-[#E8E5EA] rounded-xl text-xs font-mono outline-none focus:border-[#B0005A]" />
              </div>
              <div>
                <label className="block text-xs font-bold text-[#25232A] mb-1">كلمة المرور (≥ 8) *</label>
                <input type="password" value={adminPwd} onChange={(e) => setAdminPwd(e.target.value)} placeholder="••••••••" className="w-full h-9 px-3 border border-[#E8E5EA] rounded-xl text-xs font-mono outline-none focus:border-[#B0005A]" />
              </div>
            </div>
          </div>
          <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#E8E5EA]">
            <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-xl text-xs font-bold text-[#6F6B75] hover:bg-[#FAFAFB] border border-[#E8E5EA]">إلغاء</button>
            <button type="button" disabled={submitting} onClick={handleProvision} className="px-5 py-2 rounded-xl bg-[#B0005A] hover:bg-[#8E0049] text-white text-xs font-bold shadow-xs disabled:opacity-50">
              {submitting ? 'جاري التأسيس...' : 'تأكيد وتأسيس المشغل 🏢'}
            </button>
          </div>
        </AppModal>
      )}
    </div>
  );
}

export default TenantSwitcherBadge;
