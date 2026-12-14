# تقرير التسليم الهندسي والتشغيلي  Little Princesses ERP (Wave 19)

## 1. البطاقة المرجعية للإصدار (Release Snapshot)
| البند | القيمة المعتمدة |
| :--- | :--- |
| **المستودع والفرع** | `atjalbournzi-star/little-princesses`  فرع `main` |
| **الكوميت المرجعي (`HEAD`)** | `7bd4ab56451d70cb0f510bced0e6a806ecf60d05` (`7bd4ab5`) |
| **تاريخ الإغلاق** | 2026-12-14 |
| **الهجرات (Migrations)** | 26 هجرة أمامية (`001` حتى `026_wave19b_cloud_inbox.sql`) + سكربتات التراجع |
| **بوابات الجودة (7-Gate CI)** | خضراء بالكامل (`All checks passed` على PR #27، #28، #29، #30) |
| **مجموعة التدقيق (Audit Suite)** | `42/42 PASS` \| `ZERO_POLLUTION=True` \| `INTEGRITY_RADAR=HEALTHY` |
| **بيئة التشغيل (Windows)** | `Waitress` WSGI + بناء الواجهة `apps/web-erp/dist` محدّث |

## 2. ملخص ما دُمج في Wave 19 (A + B)
- **PR #27 (`4e20bd5`):** محرك المزامنة المحلي-أولاً (`sync_outbox`, `sync_node_state`  هجرة `025`)، مشغّل ويندوز الإنتاجي `scripts/run_prod_windows.py`، والعامل المستقل `scripts/run_sync_worker.py`.
- **PR #28 (`f595339`):** صندوق الوارد السحابي المعزول بـ RLS (`sync_cloud_inbox`  هجرة `026`)، بوابة المراجعة والاعتماد، وشارة الحالة `SyncStatusBadge` ونافذة `CloudInboxModal`.
- **PR #29 (`ee2f1eb`):** دورة المزامنة الكاملة `run_full_sync_cycle`، التحويل الرسمي للسجلات (`inbox_materialize.py`: `customer_lead` / `draft_order` / `studio_measurement`)، وإظهار شارة الحالة في `/hub`.
- **PR #30 (`7bd4ab5`):** توحيد ظهور شارة المزامنة في المستوى الثاني (`SuitePortalView.jsx`) وتفعيل زر مزامنة الآن لدور `platform_super_admin`.

## 3. أوامر التشغيل اليومي على ويندوز
```powershell
# تشغيل الخادم الأساسي على المنفذ 5000
python -u scripts\run_prod_windows.py --service core

# تشغيل المنظومة الكاملة مع عامل المزامنة
python -u scripts\run_prod_windows.py --service all --with-sync

# فحص دورة مزامنة واحدة يدوياً
python -u scripts\run_sync_worker.py --once
```