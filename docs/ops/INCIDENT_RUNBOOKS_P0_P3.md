# أدلة الاستجابة للحوادث التشغيلية  Little Princesses ERP (Incident Runbooks P0P3)

## تصنيف مستويات الخطورة واتفاقية الاستجابة (SLA)
| المستوى | الوصف | زمن الاستجابة | زمن الاحتواء المستهدف |
| :--- | :--- | :--- | :--- |
| **P0 (Critical)** | توقف كامل للنظام، فشل `/api/v1/ready`، انحراف محاسبي في `Integrity Radar`، أو كسر سلسلة التدقيق `audit_logs` | <= 10 دقائق | <= 30 دقيقة |
| **P1 (High)** | تشبّع حوض الاتصالات (`Pool > 80%`)، ارتفاع أخطاء `5xx`، أو فشل النسخة الاحتياطية اليومية المشفّرة | <= 20 دقيقة | <= 60 دقيقة |
| **P2 (Medium)** | تكدّس طابور المزامنة `Sync Outbox / DLQ` أو تأخر إرسال فواتير `ZATCA Phase 2` | <= 60 دقيقة | <= 4 ساعات |
| **P3 (Low)** | تنبيه تحذيري غير مؤثر على المعاملات المالية أو ميزة تجريبية معطّلة via Feature Flag | يوم عمل | دورة الصيانة القادمة |

## دليل P0-A: انحراف محاسبي في Integrity Radar أو ميزان المراجعة
1. تفعيل وضع القراءة فقط للميزة المتأثرة فوراً عبر تعطيل الـ Feature Flag الخاص بها (`set_feature_flag(..., is_enabled=False)`).
2. تشغيل تشخيص القراءة فقط: `run_eod_health_and_financial_digest(tenant_id, run_scale1_maintenance=False)` و`get_reconciliations_pg()` لتحديد الحساب أو المستند المتأثر.
3. **ممنوع** تعديل أو حذف أي قيد مرحّل؛ تُعالج أي تسوية حصراً عبر قيد عكسي رسمي (`pg_ifrs_reversal`).

## دليل P0-B: توقف قاعدة البيانات أو فشل `/api/v1/ready` (HTTP 503)
1. التحقق من حالة Supabase PG 17.6 وحدود Supavisor (`DB_POOL_MAX`) وفحص الاستعلامات العالقة (`pg_stat_activity`).
2. إعادة تدوير حوض الاتصالات (`db_client.reset_pool()`) أو إعادة تشغيل حاوية التطبيق.
3. في حال تلف البيانات لا قدر الله، اتبع خطة الاستعادة من أحدث نسخة مشفّرة (`.enc`) عبر `decrypt_and_verify_backup` + `execute_tenant_restore`.

## دليل P1: تكدّس Sync Outbox أو فشل النسخ الاحتياطي
1. فحص سجلات `FAILED` / `DEAD_LETTER` في `public.sync_outbox` وإعادة جدولتها بعد زوال العائق الشبكي.
2. تشغيل نسخة احتياطية مشفّرة يدوية فورية: `python -X utf8 scripts/backup_encrypted_offsite.py` والتحقق من تطابق `cipher_sha256`.
