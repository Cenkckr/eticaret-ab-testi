-- ============================================================================
-- RFM (Recency, Frequency, Monetary) Segmentation — PostgreSQL 16
-- Uses dynamic snapshot date (MAX(invoice_date) + 1 day) — no hardcoded dates.
-- ============================================================================

WITH valid_orders AS (
    SELECT
        customer_id,
        invoice_no,
        invoice_date,
        order_revenue
    FROM orders
    WHERE is_cancelled = FALSE
      AND customer_id IS NOT NULL
      AND order_revenue > 0
),
snapshot_ref AS (
    SELECT MAX(invoice_date)::DATE + INTERVAL '1 day' AS snapshot_date
    FROM valid_orders
),
rfm_base AS (
    SELECT
        o.customer_id,
        EXTRACT(DAY FROM (s.snapshot_date - MAX(o.invoice_date)))::INTEGER AS recency_days,
        COUNT(DISTINCT o.invoice_no)::INTEGER AS frequency,
        ROUND(SUM(o.order_revenue)::NUMERIC, 2) AS monetary,
        ROUND((SUM(o.order_revenue) / COUNT(DISTINCT o.invoice_no))::NUMERIC, 2) AS avg_order_value,
        MIN(o.invoice_date)::DATE AS first_order_date,
        MAX(o.invoice_date)::DATE AS last_order_date
    FROM valid_orders o
    CROSS JOIN snapshot_ref s
    GROUP BY o.customer_id, s.snapshot_date
),
rfm_scored AS (
    SELECT
        customer_id,
        recency_days,
        frequency,
        monetary,
        avg_order_value,
        first_order_date,
        last_order_date,
        NTILE(5) OVER (ORDER BY recency_days DESC, customer_id ASC) AS r_score,
        NTILE(5) OVER (ORDER BY frequency ASC, monetary ASC, customer_id ASC) AS f_score,
        NTILE(5) OVER (ORDER BY monetary ASC, frequency ASC, customer_id ASC) AS m_score
    FROM rfm_base
)
SELECT
    customer_id,
    recency_days,
    frequency,
    monetary,
    avg_order_value,
    first_order_date,
    last_order_date,
    r_score,
    f_score,
    m_score,
    (r_score * 100 + f_score * 10 + m_score) AS rfm_code,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
        WHEN r_score >= 3 AND f_score >= 4 THEN 'Loyal Customers'
        WHEN r_score >= 4 AND f_score BETWEEN 2 AND 3 THEN 'Potential Loyalist'
        WHEN r_score = 5 AND f_score = 1 THEN 'New Customers'
        WHEN r_score = 4 AND f_score = 1 THEN 'Promising'
        WHEN r_score = 3 AND f_score = 3 THEN 'Need Attention'
        WHEN r_score = 3 AND f_score <= 2 THEN 'About to Sleep'
        WHEN r_score <= 2 AND f_score >= 4 AND m_score >= 4 THEN 'Cant Lose Them'
        WHEN r_score <= 2 AND f_score >= 3 THEN 'At Risk'
        WHEN r_score = 2 AND f_score <= 2 THEN 'Hibernating'
        ELSE 'Lost'
    END AS segment
FROM rfm_scored
ORDER BY monetary DESC;
