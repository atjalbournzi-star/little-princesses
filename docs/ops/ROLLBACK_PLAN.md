# خطة التراجع الآمن  Little Princesses ERP (Rollback Plan)

## 1. التراجع الفوري على مستوى الميزات (Zero-Downtime Kill Switch  < 5 ثوانٍ)
- تعطيل أي ميزة جديدة فوراً دون إعادة نشر أو إيقاف الخادم عبر جدول `public.feature_flags`:
  `set_feature_flag(tenant_id, '<flag_key>', False, updated_by='SRE-ONCALL')` (يُبطل الكاش لحظياً).

## 2. التراجع على مستوى التطبيق (Application Binary / Container Rollback  < 3 دقائق)
1. إعادة نشر الالتزام السابق المستقر على فرع `main` عبر منصة الاستضافة أو إعادة تشغيل الخدمة على الوسم السابق.
2. التحقق من عودة `GET /api/v1/health` و`GET /api/v1/ready` إلى الحالة `200 OK`.

## 3. التراجع على مستوى قاعدة البيانات (Database Migration Rollback)
- **القاعدة الذهبية:** جميع الهجرات من `036` فصاعداً تتبع نمط Expand-Contract المتوافق مع الإصدار السابق؛ لذا فإن تراجع التطبيق لا يتطلب غالباً تراجع القاعدة.
- عند الضرورة القصوى للتراجع عن آخر هجرة `NNN`:
  1. أخذ نسخة احتياطية مشفّرة فورية (`scripts/backup_encrypted_offsite.py`).
  2. مراجعة ملف التراجع المرافق `migrations/NNN_rollback.sql` وتنفيذه داخل معاملة محكومة.
  3. تشغيل `run_eod_health_and_financial_digest` و`Integrity Radar` لتأكيد سلامة البيانات والقيود بنسبة 100%.
