-- ============================================================================
-- Monthly Cohort Retention, ARPU & Cumulative LTV — PostgreSQL 16
-- ============================================================================

WITH valid_orders AS (
    SELECT
        customer_id,
        invoice_no,
        DATE_TRUNC('month', invoice_date)::DATE AS order_month,
        order_revenue
    FROM orders
    WHERE is_cancelled = FALSE
      AND customer_id IS NOT NULL
      AND order_revenue > 0
),
customer_cohorts AS (
    SELECT
        customer_id,
        MIN(order_month) AS cohort_month
    FROM valid_orders
    GROUP BY customer_id
),
cohort_activity AS (
    SELECT
        c.cohort_month,
        (
            (EXTRACT(YEAR FROM o.order_month)::INTEGER - EXTRACT(YEAR FROM c.cohort_month)::INTEGER) * 12
            + (EXTRACT(MONTH FROM o.order_month)::INTEGER - EXTRACT(MONTH FROM c.cohort_month)::INTEGER)
        ) AS cohort_index,
        o.customer_id,
        o.order_revenue
    FROM valid_orders o
    JOIN customer_cohorts c ON o.customer_id = c.customer_id
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(DISTINCT customer_id)::INTEGER AS cohort_size
    FROM customer_cohorts
    GROUP BY cohort_month
),
cohort_agg AS (
    SELECT
        a.cohort_month,
        a.cohort_index,
        s.cohort_size,
        COUNT(DISTINCT a.customer_id)::INTEGER AS active_customers,
        ROUND(SUM(a.order_revenue)::NUMERIC, 2) AS period_revenue
    FROM cohort_activity a
    JOIN cohort_sizes s ON a.cohort_month = s.cohort_month
    GROUP BY a.cohort_month, a.cohort_index, s.cohort_size
)
SELECT
    cohort_month,
    cohort_index,
    cohort_size,
    active_customers,
    ROUND((active_customers::NUMERIC / NULLIF(cohort_size, 0)), 4) AS retention_rate,
    period_revenue,
    ROUND((period_revenue / NULLIF(cohort_size, 0)), 2) AS arpu,
    ROUND(
        (SUM(period_revenue) OVER (
            PARTITION BY cohort_month
            ORDER BY cohort_index
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) / NULLIF(cohort_size, 0)),
        2
    ) AS cumulative_ltv
FROM cohort_agg
ORDER BY cohort_month, cohort_index;
