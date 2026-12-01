import os

files = [
    'apps/web-erp/src/styles/index.css',
    'apps/web-erp/src/App.jsx',
    'apps/web-erp/src/components/AppLayout.jsx',
    'apps/web-erp/src/features/Vouchers.jsx',
    'apps/web-erp/src/features/vouchers/components/ReceiptVoucherModal.jsx',
    'apps/web-erp/src/features/vouchers/components/PaymentVoucherModal.jsx',
    'apps/web-erp/src/features/vouchers/components/JournalVoucherModal.jsx',
    'apps/web-erp/src/features/vouchers/components/VoucherViewModal.jsx',
    'apps/web-erp/src/features/vouchers/components/VoucherReversalModal.jsx',
    'apps/web-erp/src/components/PrintModal.jsx',
    'apps/web-erp/src/components/LoginModal.jsx',
    'apps/web-erp/src/components/UsersModal.jsx',
]

print("=== LINE COUNT VERIFICATION (Limit: 220 lines) ===")
all_pass = True
for f in files:
    path = os.path.normpath(f)
    if not os.path.exists(path):
        print(f"MISSING: {f}")
        all_pass = False
        continue
    with open(path, 'r', encoding='utf-8') as fh:
        lines = len(fh.readlines())
    status = "PASS" if lines <= 220 else "FAIL"
    if lines > 220:
        all_pass = False
    print(f"[{status}] {f:<55} : {lines:>3} lines")

print("===================================================")
if all_pass:
    print("ALL FILES PASS THE STRICT <= 220 LINES STANDARD!")
else:
    print("FAILURES DETECTED!")
