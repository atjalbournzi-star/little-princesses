# شهادة الإثبات الآلي للامتثال الرقابي والمالي (Automated Compliance Evidence)
**الكوميت المرجعي:** `7bd4ab5` | **وقت الاستخراج:** `2026-12-14 15:17:07` | **نوع الفحص:** `Read-Only Live DB Audit`

## 1. ملخص المؤشرات المثبتة حياً على قاعدة البيانات
| البند الرقابي | النتيجة الحية | الحالة |
| :--- | :---: | :---: |
| إجمالي تريجرات الحماية والرقابة النشطة (`Triggers`) | `32` من أصل `45` | **PASS** |
| الجداول المعزولة بسياسات `PostgreSQL RLS` | `62` جدول | **PASS** |
| الأعمدة المالية بدقة `NUMERIC` (Zero-Float) | `238` عمود | **PASS** |
| حسابات ضريبة القيمة المضافة (`ACC-109 / ACC-204`) | `2` حسابات مفعّلة | **PASS** |
| سجلات التدقيق الموثقة حالياً (`audit_logs`) | `333` سجل | **PASS** |

## 2. تريجرات منع الحذف والتعديل وإقفال الفترات المفعّلة فعلياً
| الجدول | اسم التريجر | حالة التفعيل |
| :--- | :--- | :---: |
| `asset_depreciation_entries` | `trg_guard_asset_depreciation_immutability` | `ENABLED` |
| `audit_logs` | `trg_guard_audit_logs_immutability` | `ENABLED` |
| `bank_reconciliations` | `trg_guard_bank_recon_immutability` | `ENABLED` |
| `chart_of_accounts` | `trg_guard_coa_type_immutability` | `ENABLED` |
| `cheques` | `trg_guard_cheques_immutability` | `ENABLED` |
| `customers` | `trg_guard_customer_deletion` | `ENABLED` |
| `employee_advances` | `trg_guard_advance_immutability` | `ENABLED` |
| `employees` | `trg_guard_employee_deletion` | `ENABLED` |
| `expense_transactions` | `trg_guard_expense_tx_immutability` | `ENABLED` |
| `expenses` | `trg_guard_expense_immutability` | `ENABLED` |
| `fixed_assets` | `trg_guard_fixed_assets_immutability` | `ENABLED` |
| `inventory` | `trg_guard_inventory_deletion` | `ENABLED` |
| `inventory_transactions` | `trg_guard_backdated_inventory_txn` | `ENABLED` |
| `inventory_transactions` | `trg_guard_inventory_transaction_immutability` | `ENABLED` |
| `journal_entries` | `trg_defer_guard_journal_entries_parent` | `ENABLED` |
| `journal_entries` | `trg_guard_journal_entries_immutability` | `ENABLED` |
| `journal_entries` | `trg_guard_journal_fiscal_period` | `ENABLED` |
| `journal_entry_lines` | `trg_defer_guard_journal_entry_balance` | `ENABLED` |
| `journal_entry_lines` | `trg_guard_journal_lines_immutability` | `ENABLED` |
| `journal_entry_lines` | `trg_guard_postable_account` | `ENABLED` |
| `journal_entry_lines` | `trg_journal_line_balance` | `ENABLED` |
| `order_items` | `trg_guard_order_items_immutability` | `ENABLED` |
| `orders` | `trg_guard_order_immutability` | `ENABLED` |
| `payments` | `trg_guard_payment_voucher_immutability` | `ENABLED` |
| `payroll` | `trg_guard_payroll_immutability` | `ENABLED` |
| `payroll_runs` | `trg_guard_payroll_run_immutability` | `ENABLED` |
| `piece_rate_logs` | `trg_guard_piece_rate_immutability` | `ENABLED` |
| `production_orders` | `trg_guard_production_order_immutability` | `ENABLED` |
| `purchase_items` | `trg_guard_posted_purchase_items_immutability` | `ENABLED` |
| `purchases` | `trg_guard_posted_purchase_immutability` | `ENABLED` |
| `warehouse_stock` | `trg_guard_warehouse_stock_active` | `ENABLED` |
| `warehouses` | `trg_guard_warehouse_immutability` | `ENABLED` |

## 3. حسابات ضريبة القيمة المضافة المفعّلة في شجرة الحسابات
| المعرف | الكود | الاسم | النوع |
| :--- | :---: | :--- | :--- |
| `ACC-109` | `109` | ضريبة القيمة المضافة - مدخلات (مستردة) | `أصول` |
| `ACC-204` | `204` | ضريبة القيمة المضافة - مخرجات (مستحقة) | `خصوم` |

## 4. الجداول المحمية بسياسات العزل (RLS)
`asset_depreciation_entries`, `audit_logs`, `bank_reconciliations`, `bank_statement_lines`, `chart_of_accounts`, `cheques`, `children`, `company_profile`, `cost_centers`, `currencies`, `customer_material_custody`, `customers`, `employee_advances`, `employees`, `expense_transactions`, `expenses`, `fiscal_periods`, `fitting_alterations`, `fixed_assets`, `idempotency_keys`, `inventory`, `inventory_transactions`, `job_roles`, `journal_entries`, `journal_entry_lines`, `measurements`, `number_sequences`, `order_items`, `order_stages`, `orders`, `payments`, `payroll`, `payroll_items`, `payroll_runs`, `piece_rate_logs`, `product_categories`, `product_variants`, `production_orders`, `products`, `purchase_items`, `purchases`, `quality_actions`, `quality_checkpoints`, `quality_complaints`, `quality_defects`, `quality_evaluations`, `quality_feedback`, `quality_inspections`, `quality_returns`, `quality_settings`, `standard_size_matrices`, `suppliers`, `sync_applied_events`, `sync_cloud_inbox`, `sync_node_state`, `sync_outbox`, `system_settings`, `tailor_commissions`, `tenants`, `users`, `warehouse_stock`, `warehouses`
