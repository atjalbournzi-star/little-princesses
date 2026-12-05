# services/pg/pg_quality_helpers.py
# Shared Quality Row Fetcher & Date Normalizer (Zero Cycles)

from .db_pool import execute_query


def fetch_quality_rows(query, date_fields):
    rows = execute_query(query, fetch_all=True)
    for r in rows:
        for k in date_fields:
            if r.get(k):
                r[k] = str(r[k])
    return rows
