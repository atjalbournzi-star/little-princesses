# 🏛️ Little Princesses ERP — Migration & Hybrid Architecture Governance (`v2.0`)
**المرجع التنفيذي المكمّل لـ `PROJECT_GOVERNANCE.md` و `PROJECT_STANDARDS.md` قبل وأثناء التحول المعماري**

---

## 1. الهيكلية المستهدفة المعتمدة (4-Component Hybrid Architecture)
1. **`apps/web-erp` (Vite + React SPA):** واجهة أمامية مفصولة 100% تتواصل عبر `/api/v1/...` فقط.
2. **`erp-core` (Modular Monolith):** قلب مالي وتشغيلي موحّد على PostgreSQL (`public` / `erp_core`) يضم 6 وحدات معزولة برمجياً:
   `identity` | `sales_crm` | `atelier` | `supply_chain` | `accounting` | `hr_payroll`.
3. **`measurement-studio` (Satellite Microservice):** معالجة صور A4 وHomography (`numpy`/`Pillow`) وجدول `studio.garment_measurements_studio` + Object Storage.
4. **`marketing-growth` (Satellite Microservice + Worker):** إدارة الحملات، Social Webhooks، وذكاء التسويق في Schema `marketing` المعزول.
5. **بوابة موحدة (API Gateway / Reverse Proxy):** نقطة دخول واحدة توحّد CORS، تمرير JWT، وحدود الطلبات.

---

## 2. قواعد العزل والاعتمادية داخل `erp-core`
- **الاتجاه الأحادي للاعتمادية (Strict Acyclic DAG):**
  - `identity` ← طبقة أساس لا تستورد من الوحدات التشغيلية.
  - `accounting` ← نواة مالية لا تستورد من `sales_crm` أو `atelier` أو `supply_chain` أو `hr_payroll`.
  - الوحدات التشغيلية تستدعي `accounting` عبر عقد صريح (`AccountingPostingContract`) وتمرّر نفس `cursor` المعاملة (`ACID`).
- **حظر الاستعلام العابر (Zero Cross-Module SQL):** يُمنع على أي وحدة تنفيذ SQL مباشر على جدول لا تملكه.
- **تجميد المسارات الموروثة (Legacy Freeze):** يُمنع إضافة أي كود إلى `unified_server.py` أو `/api/gas` أو SQLite `get_db()`؛ وتُزال تدريجياً.

---

## 3. عقود التكامل، الدقة المالية، والـ Schemas
- **الدقة المالية عبر الشبكة (Zero-Float Wire Contract):** تُمرّر المبالغ بين المكوّنات كسلاسل عشرية دقيقة (`str(Decimal)`) وتُحفظ كـ `NUMERIC(18, 4)`.
- **عقد `measurement-studio` ➔ `erp-core`:**
  - إزالة قيد `REFERENCES customers(id)` عند العزل في Schema `studio`.
  - منع `UPDATE production_orders` المباشر؛ يتم الاعتماد عبر Endpoint مؤمّن في `erp-core` يحمل **Service JWT + `Idempotency-Key`**.
- **عقد `marketing-growth` ⇄ `erp-core`:**
  - يُمنع أي `LEFT JOIN` على `products` أو `customers`؛ تُستخدم معرّفات مرجعية وSnapshots أو API مقنّن.
  - التحقق من التوقيع الرقمي (HMAC) لجميع Webhooks قبل المعالجة.
- **حظر الـ DDL أثناء التشغيل (`No Runtime DDL`):** كل تعديل بنية يتم عبر Migrations مرقّمة وقابلة للعكس.
- **سياسة هجرة الصور (`Expand → Dual-Read → Backfill → Contract`):** رفع الصور الجديدة لـ Object Storage مع دعم القراءة المزدوجة حتى اكتمال ترحيل الصور القديمة 100%.

---

## 4. حوكمة الواجهة المفصولة (`apps/web-erp`)
- **استمرار سقف الأسطر:** الحد الأقصى الصارم **220 سطراً** لكل ملف مع هيكلية (`utils/`, `hooks/`, `components/`, `[Feature].jsx`).
- **تحديث آلية التحميل:** استبدال `<script type="text/babel">` و`window.*` و`?v=...` بـ **ES Modules (`import`/`export`)** وContent Hashing من Vite.
- **التحميل الكسول (Code Splitting):** تحميل حزم `measurement/` (25 ملفاً) و`marketing/` (12 ملفاً) عبر `React.lazy` مع تفعيلها بالصلاحيات (`RBAC`) بدلاً من `ENABLE_PHASE2_MODULES = false`.
- **مصدر الحقيقة الواحد:** إزالة `supabaseClient.js` و`loadAllData()` ومنطق المحاسبة المكرر في المتصفح؛ الجلب يكون حسب الشاشة النشطة فقط.

---

## 5. حوكمة الأمان والتنفيذ عبر المراحل (Phased Execution & DoD)
- **ترقية التوثيق:** الانتقال من `itsdangerous` المتماثل إلى **Asymmetric JWT (RS256/EdDSA)** تصدره `identity` وتتحقق منه البوابة والأقمار الصناعية بالمفتاح العام.
- **عزل الأسرار:** ملف `.env` مستقل لكل مكوّن؛ حظر أي سر أو مفتاح قاعدة بيانات داخل `VITE_*`.
- **قاعدة السبرنت:** ممنوع خلط ميزات تجارية جديدة مع مهام إعادة الهيكلة في نفس الـ Commit؛ تُنفّذ كل مرحلة في محادثة/فرع مركز ومستقل.

### بوابات القبول الإلزامية قبل إغلاق أي مرحلة (Definition of Done):
1. **بوابة الحجم:** نجاح `scripts/audit_standards.ps1` و`tests/check_line_counts.py` (**0 ملفات > 220 سطراً**).
2. **بوابة الحوكمة:** نجاح `python tests/test_governance_scenarios.py` (**10/10**).
3. **بوابة النزاهة المالية (`0.00 YER`):** نجاح `python tests/read_only_integrity_audit.py` وتطابق المعادلات الخمس في `pg_integrity_radar.py`.
4. **بوابة الانحدار:** نجاح اختبارات البيع، التفصيل، عكس السندات، والمشتريات (`pytest` / `unittest`).
5. **بوابة التشغيل والرجوع الآمن:** نجاح البناء (`vite build`)، استجابة `/api/v1/health`، ووجود نقطة رجوع فورية (Git Tag + DB Snapshot).
