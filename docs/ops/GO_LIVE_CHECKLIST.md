# دليل وخطة الإطلاق للإنتاج  Little Princesses ERP (Go-Live Checklist)

## 1. مرحلة ما قبل الإطلاق (T-24h  Pre-Flight & Staging Parity)
- [ ] التأكد من مطابقة بيئة Staging لملف `staging.env.example` واجتياز Workflow `Staging Promotion & Production Readiness Gate`.
- [ ] التحقق من ضبط جميع متغيرات `production.env.example` عبر Vault/Secrets (`APP_ENV=production`, `DEBUG=false`, `sslmode=require`, `SECRET_KEY >= 32`, `JWT_PRIVATE_KEY_PATH`, `PII_ENCRYPTION_KEY`, `BACKUP_ENCRYPTION_KEY >= 32`).
- [ ] معاينة الهجرات السحابية دون تنفيذ: `python -X utf8 scripts/run_migrations.py --dry-run` والتأكد من `applied=0` وأن السجل مطابق (`49/49`).
- [ ] تشغيل فحص الجاهزية القرائي الـ 15: `python -X utf8 scripts/golive_cutover_tool.py --tenant-id <TENANT_ID>` والتأكد من `15/15 PASS`.

## 2. مرحلة التهيئة والنسخ الاحتياطي المشفّر (T-2h  Cutover Window)
- [ ] أخذ نسخة احتياطية مشفّرة خارج الموقع قبل أي تعديل:
  `python -X utf8 scripts/backup_encrypted_offsite.py --tenant-id <TENANT_ID> --provider r2`
- [ ] التحقق من وجود ملف `.enc.manifest.json` وملف `.enc.sha256` في المخزن الخارجي.
- [ ] تجهيز ملف الأرصدة الافتتاحية المتوازن (`opening_balances.json` بصيغة نصية `Decimal` فقط: نقدية، بنوك، مخزون، ذمم عملاء وموردين، أصول ثابتة مقابل رأس المال الافتتاحي).
- [ ] معاينة القيد الافتتاحي بوضع Dry-Run: `python -X utf8 scripts/golive_cutover_tool.py --tenant-id <TENANT_ID> --opening-json opening_balances.json`.
- [ ] اعتماد الترحيل الفعلي للأرصدة الافتتاحية: `python -X utf8 scripts/golive_cutover_tool.py --tenant-id <TENANT_ID> --opening-json opening_balances.json --execute`.

## 3. مرحلة التحقق بعد الإطلاق (T+0  Post-Cutover Verification)
- [ ] فحص نقاط الصحة والجاهزية: `GET /api/v1/health` (200) و`GET /api/v1/ready` (200).
- [ ] تشغيل بوابة الدخان القرائية: `python -X utf8 scripts/smoke_post_deploy.py --base-url https://<PROD_DOMAIN> --require-integrity`.
- [ ] تفعيل Feature Flags التدريجية لكل مستأجر (`pg_feature_flags.set_feature_flag`) ومراقبة `live_alerter` وملخص الإقفال اليومي (`run_eod_health_and_financial_digest`).
