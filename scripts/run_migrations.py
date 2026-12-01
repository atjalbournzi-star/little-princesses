# scripts/run_migrations.py
# Explicit Versioned Migration Runner (Replaces Runtime DDL)
# Architectural Standards: Strictly <= 220 lines per file

import os
import sys
import glob

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
from db_client import get_db_cursor

load_dotenv()


def run_all_migrations(dry_run: bool = False):
    mig_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'migrations'))
    sql_files = sorted(
        f for f in glob.glob(os.path.join(mig_dir, '[0-9][0-9][0-9]_*.sql'))
        if not f.endswith('_rollback.sql')
    )
    print(f"Found {len(sql_files)} numbered migrations in {mig_dir}")
    for path in sql_files:
        name = os.path.basename(path)
        if dry_run:
            print(f"  [DRY-RUN] {name}")
            continue
        with open(path, 'r', encoding='utf-8') as f:
            sql = f.read()
        with get_db_cursor(commit=True) as cur:
            cur.execute(sql)
        print(f"  [APPLIED] {name}")


if __name__ == '__main__':
    is_dry = '--dry-run' in sys.argv
    run_all_migrations(dry_run=is_dry)
