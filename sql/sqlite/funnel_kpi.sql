-- ============================================================================
-- Customer Lifecycle Funnel & Pareto Revenue Concentration — SQLite 3.49
-- ============================================================================

WITH customer_stats AS (
    SELECT
        customer_id,
        COUNT(DISTINCT invoice_no) AS order_count,
        SUM(order_revenue) AS total_revenue
    FROM orders
    WHERE is_cancelled = 0
      AND customer_id IS NOT NULL
      AND order_revenue > 0
    GROUP BY customer_id
),
ranked AS (
    SELECT
        customer_id,
        order_count,
        total_revenue,
        NTILE(5) OVER (ORDER BY total_revenue DESC, customer_id ASC) AS spend_quintile,
        NTILE(10) OVER (ORDER BY total_revenue DESC, customer_id ASC) AS spend_decile
    FROM customer_stats
)
SELECT
    COUNT(*) AS stage_1_plus_orders,
    SUM(CASE WHEN order_count >= 2 THEN 1 ELSE 0 END) AS stage_2_plus_repeat,
    SUM(CASE WHEN order_count >= 4 THEN 1 ELSE 0 END) AS stage_4_plus_loyal,
    SUM(CASE WHEN spend_decile = 1 THEN 1 ELSE 0 END) AS stage_top_decile_vip,
    ROUND(SUM(total_revenue), 2) AS total_net_revenue,
    ROUND(SUM(CASE WHEN spend_quintile = 1 THEN total_revenue ELSE 0.0 END), 2) AS top_20pct_revenue,
    ROUND(
        SUM(CASE WHEN spend_quintile = 1 THEN total_revenue ELSE 0.0 END) / NULLIF(SUM(total_revenue), 0),
        4
    ) AS top_20pct_revenue_share
FROM ranked;
