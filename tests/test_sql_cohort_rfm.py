"""Integration tests verifying SQLite SQL scripts (schema, rfm, cohort, funnel_kpi)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

SQL_DIR = Path(__file__).resolve().parent.parent / "sql" / "sqlite"


def _build_fixture_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))

    customers = [
        (1, "UK", "2024-01-05 10:00:00"),
        (2, "UK", "2024-01-12 11:00:00"),
        (3, "DE", "2024-02-03 12:00:00"),
        (4, "FR", "2024-01-20 09:00:00"),
        (5, "UK", "2024-03-01 15:00:00"),
    ]
    conn.executemany("INSERT INTO customers VALUES (?, ?, ?)", customers)

    orders = [
        # Customer 1: Champion (recent, frequent, high spend)
        ("INV1", 1, "2024-01-05 10:00:00", "2024-01-01", "UK", 500.0, 10, 0),
        ("INV2", 1, "2024-02-05 10:00:00", "2024-02-01", "UK", 600.0, 12, 0),
        ("INV3", 1, "2024-03-10 10:00:00", "2024-03-01", "UK", 700.0, 14, 0),
        ("INV4", 1, "2024-03-25 10:00:00", "2024-03-01", "UK", 800.0, 16, 0),
        # Cancelled order should be excluded from all metrics
        ("CINV1", 1, "2024-03-26 10:00:00", "2024-03-01", "UK", 9999.0, 50, 1),
        # Customer 2: One-time Jan buyer
        ("INV5", 2, "2024-01-12 11:00:00", "2024-01-01", "UK", 100.0, 2, 0),
        # Customer 3: Feb buyer + repeat in Mar
        ("INV6", 3, "2024-02-03 12:00:00", "2024-02-01", "DE", 250.0, 5, 0),
        ("INV7", 3, "2024-03-15 12:00:00", "2024-03-01", "DE", 300.0, 6, 0),
        # Customer 4: Old Jan buyer
        ("INV8", 4, "2024-01-20 09:00:00", "2024-01-01", "FR", 50.0, 1, 0),
        # Customer 5: Recent Mar buyer
        ("INV9", 5, "2024-03-20 15:00:00", "2024-03-01", "UK", 150.0, 3, 0),
    ]
    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)", orders)
    conn.commit()
    return conn


def test_rfm_sql_excludes_cancelled_and_scores_champion() -> None:
    conn = _build_fixture_db()
    rfm = pd.read_sql_query((SQL_DIR / "rfm.sql").read_text(encoding="utf-8"), conn)
    conn.close()

    assert len(rfm) == 5
    cust1 = rfm.loc[rfm["customer_id"] == 1].iloc[0]
    assert cust1["monetary"] == 2600.0  # cancelled 9999 excluded
    assert cust1["frequency"] == 4
    assert cust1["r_score"] == 5
    assert cust1["f_score"] == 5
    assert cust1["m_score"] == 5
    assert cust1["segment"] == "Champions"


def test_cohort_sql_retention_and_monotonic_ltv() -> None:
    conn = _build_fixture_db()
    cohort = pd.read_sql_query((SQL_DIR / "cohort.sql").read_text(encoding="utf-8"), conn)
    conn.close()

    m0 = cohort.loc[cohort["cohort_index"] == 0]
    assert (m0["retention_rate"] == 1.0).all()

    for _, grp in cohort.groupby("cohort_month"):
        assert grp.sort_values("cohort_index")["cumulative_ltv"].is_monotonic_increasing

    jan_m0 = cohort.loc[(cohort["cohort_month"] == "2024-01") & (cohort["cohort_index"] == 0)].iloc[0]
    jan_m1 = cohort.loc[(cohort["cohort_month"] == "2024-01") & (cohort["cohort_index"] == 1)].iloc[0]
    assert jan_m0["cohort_size"] == 3
    assert jan_m1["active_customers"] == 1
    assert abs(jan_m1["retention_rate"] - round(1 / 3, 4)) < 1e-6


def test_funnel_kpi_sql() -> None:
    conn = _build_fixture_db()
    fk = pd.read_sql_query((SQL_DIR / "funnel_kpi.sql").read_text(encoding="utf-8"), conn).iloc[0]
    conn.close()

    assert fk["stage_1_plus_orders"] == 5
    assert fk["stage_2_plus_repeat"] == 2
    assert fk["stage_4_plus_loyal"] == 1
    assert fk["total_net_revenue"] == 3450.0  # excludes cancelled 9999
