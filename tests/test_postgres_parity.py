"""PostgreSQL 16 vs SQLite 3.49 SQL parity integration tests.

Requires environment variable POSTGRES_DSN (e.g.
postgresql://analytics:analytics_local@localhost:5432/abtest_analytics)
and the psycopg package. Run with:
    pytest -v -m postgres
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"
SQLITE_DIR = SQL_DIR / "sqlite"

FIXTURE_CUSTOMERS = [
    (1, "UK", "2024-01-05 10:00:00"),
    (2, "UK", "2024-01-12 11:00:00"),
    (3, "DE", "2024-02-03 12:00:00"),
    (4, "FR", "2024-01-20 09:00:00"),
    (5, "UK", "2024-03-01 15:00:00"),
    (6, "NL", "2024-01-08 08:30:00"),
    (7, "ES", "2024-02-14 14:20:00"),
    (8, "UK", "2024-02-22 16:45:00"),
    (9, "DE", "2024-03-05 13:10:00"),
    (10, "FR", "2024-03-18 17:00:00"),
    (11, "UK", "2024-04-02 10:30:00"),
    (12, "IT", "2024-04-10 12:00:00"),
]

FIXTURE_ORDERS = [
    # Customer 1: Champion (4 months active, high spend, plus cancelled order)
    ("INV01", 1, "2024-01-05 10:00:00", "2024-01-01", "UK", 500.00, 10, 0),
    ("INV02", 1, "2024-02-05 10:00:00", "2024-02-01", "UK", 600.00, 12, 0),
    ("INV03", 1, "2024-03-10 10:00:00", "2024-03-01", "UK", 700.00, 14, 0),
    ("INV04", 1, "2024-04-15 10:00:00", "2024-04-01", "UK", 800.00, 16, 0),
    ("CINV1", 1, "2024-04-16 10:00:00", "2024-04-01", "UK", 9999.00, 50, 1),
    # Customer 2: Jan + Mar buyer
    ("INV05", 2, "2024-01-12 11:00:00", "2024-01-01", "UK", 120.50, 2, 0),
    ("INV06", 2, "2024-03-12 11:00:00", "2024-03-01", "UK", 179.50, 3, 0),
    # Customer 3: Feb + Mar + Apr buyer
    ("INV07", 3, "2024-02-03 12:00:00", "2024-02-01", "DE", 250.00, 5, 0),
    ("INV08", 3, "2024-03-15 12:00:00", "2024-03-01", "DE", 300.00, 6, 0),
    ("INV09", 3, "2024-04-12 12:00:00", "2024-04-01", "DE", 350.00, 7, 0),
    # Customer 4: Old Jan buyer (tied total spend 150.00 with Customer 5)
    ("INV10", 4, "2024-01-20 09:00:00", "2024-01-01", "FR", 150.00, 3, 0),
    # Customer 5: Mar buyer (tied total spend 150.00 with Customer 4)
    ("INV11", 5, "2024-03-01 15:00:00", "2024-03-01", "UK", 150.00, 3, 0),
    # Customer 6: Frequent buyer across all 4 months
    ("INV12", 6, "2024-01-08 08:30:00", "2024-01-01", "NL", 400.00, 8, 0),
    ("INV13", 6, "2024-02-08 08:30:00", "2024-02-01", "NL", 420.00, 9, 0),
    ("INV14", 6, "2024-03-08 08:30:00", "2024-03-01", "NL", 440.00, 10, 0),
    ("INV15", 6, "2024-04-08 08:30:00", "2024-04-01", "NL", 460.00, 11, 0),
    ("INV16", 6, "2024-04-16 14:00:00", "2024-04-01", "NL", 280.00, 6, 0),
    # Customer 7: Feb buyer + repeat in Feb + Apr (tied spend 300.00 with Customer 2)
    ("INV17", 7, "2024-02-14 14:20:00", "2024-02-01", "ES", 100.00, 2, 0),
    ("INV18", 7, "2024-02-20 14:20:00", "2024-02-01", "ES", 100.00, 2, 0),
    ("INV19", 7, "2024-04-05 14:20:00", "2024-04-01", "ES", 100.00, 2, 0),
    # Customer 8: Feb buyer only, plus a cancelled order
    ("INV20", 8, "2024-02-22 16:45:00", "2024-02-01", "UK", 75.25, 1, 0),
    ("CINV2", 8, "2024-02-23 16:45:00", "2024-02-01", "UK", 500.00, 10, 1),
    # Customer 9: Mar + Apr buyer
    ("INV21", 9, "2024-03-05 13:10:00", "2024-03-01", "DE", 210.00, 4, 0),
    ("INV22", 9, "2024-04-09 13:10:00", "2024-04-01", "DE", 290.00, 5, 0),
    # Customer 10: Mar repeat buyer (2 orders in same month)
    ("INV23", 10, "2024-03-18 17:00:00", "2024-03-01", "FR", 90.00, 2, 0),
    ("INV24", 10, "2024-03-25 17:00:00", "2024-03-01", "FR", 110.00, 2, 0),
    # Customer 11: Recent Apr buyer (2 orders)
    ("INV25", 11, "2024-04-02 10:30:00", "2024-04-01", "UK", 330.00, 6, 0),
    ("INV26", 11, "2024-04-14 10:30:00", "2024-04-01", "UK", 220.00, 4, 0),
    # Customer 12: Single Apr buyer
    ("INV27", 12, "2024-04-10 12:00:00", "2024-04-01", "IT", 640.00, 8, 0),
    # Zero/negative order ignored by valid_orders filter
    ("INV28", 12, "2024-04-11 12:00:00", "2024-04-01", "IT", 0.00, 1, 0),
    ("INV29", 5, "2024-03-02 15:00:00", "2024-03-01", "UK", -50.00, 1, 0),
]


def _setup_sqlite() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript((SQLITE_DIR / "schema.sql").read_text(encoding="utf-8"))
    conn.executemany("INSERT INTO customers VALUES (?, ?, ?)", FIXTURE_CUSTOMERS)
    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)", FIXTURE_ORDERS)
    conn.commit()
    return conn


def _setup_postgres(dsn: str) -> Any:
    import psycopg

    conn = psycopg.connect(dsn)
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS ab_experiments, order_items, orders, customers CASCADE;")
        cur.execute((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        cur.executemany(
            "INSERT INTO customers (customer_id, country, first_order_date) VALUES (%s, %s, %s)",
            FIXTURE_CUSTOMERS,
        )
        pg_orders = [
            (inv, cid, dt, mo, ctry, rev, qty, bool(canc))
            for inv, cid, dt, mo, ctry, rev, qty, canc in FIXTURE_ORDERS
        ]
        cur.executemany(
            """
            INSERT INTO orders (
                invoice_no, customer_id, invoice_date, invoice_month,
                country, order_revenue, total_quantity, is_cancelled
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            pg_orders,
        )
    conn.commit()
    return conn


def _query_pg(conn: Any, sql_text: str) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(sql_text)
        cols = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
    return pd.DataFrame(rows, columns=cols)


@pytest.mark.postgres
def test_postgres_vs_sqlite_sql_parity() -> None:
    dsn = os.environ.get("POSTGRES_DSN", "").strip()
    if not dsn:
        pytest.fail("POSTGRES_DSN environment variable is required for postgres parity tests.")

    sq_conn = _setup_sqlite()
    pg_conn = _setup_postgres(dsn)
    try:
        # 1. RFM parity
        sq_rfm = pd.read_sql_query((SQLITE_DIR / "rfm.sql").read_text(encoding="utf-8"), sq_conn)
        pg_rfm = _query_pg(pg_conn, (SQL_DIR / "rfm.sql").read_text(encoding="utf-8"))
        sq_rfm = sq_rfm.sort_values("customer_id").reset_index(drop=True)
        pg_rfm = pg_rfm.sort_values("customer_id").reset_index(drop=True)

        assert len(pg_rfm) == len(sq_rfm) == 12
        for col in ("customer_id", "recency_days", "frequency", "r_score", "f_score", "m_score", "rfm_code"):
            assert pg_rfm[col].astype(int).tolist() == sq_rfm[col].astype(int).tolist(), f"Mismatch in RFM {col}"
        for col in ("monetary", "avg_order_value"):
            assert pg_rfm[col].astype(float).tolist() == pytest.approx(
                sq_rfm[col].astype(float).tolist(), abs=1e-6
            ), f"Mismatch in RFM {col}"
        assert pg_rfm["segment"].astype(str).tolist() == sq_rfm["segment"].astype(str).tolist()

        # 2. Cohort parity
        sq_cohort = pd.read_sql_query((SQLITE_DIR / "cohort.sql").read_text(encoding="utf-8"), sq_conn)
        pg_cohort = _query_pg(pg_conn, (SQL_DIR / "cohort.sql").read_text(encoding="utf-8"))
        sq_cohort["cohort_month"] = sq_cohort["cohort_month"].astype(str).str.slice(0, 7)
        pg_cohort["cohort_month"] = pg_cohort["cohort_month"].astype(str).str.slice(0, 7)
        sq_cohort = sq_cohort.sort_values(["cohort_month", "cohort_index"]).reset_index(drop=True)
        pg_cohort = pg_cohort.sort_values(["cohort_month", "cohort_index"]).reset_index(drop=True)

        assert len(pg_cohort) == len(sq_cohort)
        assert pg_cohort["cohort_month"].tolist() == sq_cohort["cohort_month"].tolist()
        for col in ("cohort_index", "cohort_size", "active_customers"):
            assert pg_cohort[col].astype(int).tolist() == sq_cohort[col].astype(int).tolist(), f"Mismatch in Cohort {col}"
        for col in ("retention_rate", "period_revenue", "arpu", "cumulative_ltv"):
            assert pg_cohort[col].astype(float).tolist() == pytest.approx(
                sq_cohort[col].astype(float).tolist(), abs=1e-6
            ), f"Mismatch in Cohort {col}"

        # 3. Funnel KPI & Pareto parity
        sq_fk = pd.read_sql_query(
            (SQLITE_DIR / "funnel_kpi.sql").read_text(encoding="utf-8"), sq_conn
        ).iloc[0]
        pg_fk = _query_pg(pg_conn, (SQL_DIR / "funnel_kpi.sql").read_text(encoding="utf-8")).iloc[0]

        for col in ("stage_1_plus_orders", "stage_2_plus_repeat", "stage_4_plus_loyal", "stage_top_decile_vip"):
            assert int(pg_fk[col]) == int(sq_fk[col]), f"Mismatch in Funnel {col}"
        for col in ("total_net_revenue", "top_20pct_revenue", "top_20pct_revenue_share"):
            assert float(pg_fk[col]) == pytest.approx(float(sq_fk[col]), abs=1e-6), f"Mismatch in Funnel {col}"
    finally:
        sq_conn.close()
        pg_conn.close()
