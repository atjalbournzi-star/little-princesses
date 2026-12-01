# scripts/backfill_images_to_storage.py
# Idempotent Backfill Script for Image Migration (Expand -> Dual-Read -> Backfill -> Contract)
# Migrates legacy Base64 images to Object Storage without deleting legacy columns.
# Architectural Standards: Strictly <= 220 lines per file

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
from db_client import get_db_cursor
from erp_core.shared.object_storage import upload_base64_image, is_base64_image

load_dotenv()

TARGETS = [
    ('products', 'id', 'image_data', 'image_url', 'products'),
    ('products', 'id', 'image_url', 'image_url', 'products'),
    ('orders', 'id', 'model_image', 'image_url', 'orders'),
    ('order_items', 'id', 'model_image', 'image_url', 'orders'),
    ('production_orders', 'id', 'model_image', 'product_image', 'atelier'),
    ('customer_material_custody', 'id', 'reference_image', 'reference_image', 'custody'),
]


def backfill_images(dry_run: bool = False, limit: int = 500):
    summary = {'scanned': 0, 'migrated': 0, 'skipped': 0, 'errors': 0}
    with get_db_cursor(commit=not dry_run) as cur:
        for table, pk, src_col, dst_col, folder in TARGETS:
            cur.execute(
                f"SELECT {pk} AS pk, {src_col} AS src, {dst_col} AS dst "
                f"FROM public.{table} WHERE {src_col} LIKE 'data:image%%' LIMIT %s;",
                (limit,),
            )
            rows = cur.fetchall() or []
            for row in rows:
                summary['scanned'] += 1
                src_val = row.get('src') or ''
                dst_val = row.get('dst') or ''
                if dst_col != src_col and dst_val and not is_base64_image(dst_val):
                    summary['skipped'] += 1
                    continue
                if not is_base64_image(src_val):
                    summary['skipped'] += 1
                    continue
                if dry_run:
                    summary['migrated'] += 1
                    continue
                try:
                    uploaded = upload_base64_image(src_val, folder, str(row['pk']))
                    cur.execute(
                        f"UPDATE public.{table} SET {dst_col} = %s WHERE {pk} = %s;",
                        (uploaded['url'], row['pk']),
                    )
                    summary['migrated'] += 1
                except Exception as exc:
                    summary['errors'] += 1
                    print(f"[WARN] {table}.{row['pk']}: {exc}")
    return summary


if __name__ == '__main__':
    is_dry = '--dry-run' in sys.argv
    stats = backfill_images(dry_run=is_dry)
    print(f"Backfill complete (dry_run={is_dry}): {stats}")
