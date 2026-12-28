-- ============================================================================
-- E-Commerce Analytics, Cohort & A/B Testing Platform — PostgreSQL 16 Schema
-- ============================================================================

CREATE TABLE IF NOT EXISTS customers (
    customer_id       BIGINT PRIMARY KEY,
    country           VARCHAR(100) NOT NULL,
    first_order_date  TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    invoice_no        VARCHAR(32) PRIMARY KEY,
    customer_id       BIGINT NOT NULL REFERENCES customers(customer_id),
    invoice_date      TIMESTAMP NOT NULL,
    invoice_month     DATE NOT NULL,
    country           VARCHAR(100) NOT NULL,
    order_revenue     NUMERIC(14, 2) NOT NULL,
    total_quantity    INTEGER NOT NULL,
    is_cancelled      BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS order_items (
    item_id           BIGSERIAL PRIMARY KEY,
    invoice_no        VARCHAR(32) NOT NULL REFERENCES orders(invoice_no),
    stock_code        VARCHAR(32) NOT NULL,
    description       TEXT,
    quantity          INTEGER NOT NULL,
    unit_price        NUMERIC(12, 4) NOT NULL,
    line_revenue      NUMERIC(14, 2) NOT NULL,
    invoice_date      TIMESTAMP NOT NULL,
    customer_id       BIGINT NOT NULL REFERENCES customers(customer_id)
);

CREATE TABLE IF NOT EXISTS ab_experiments (
    id                BIGSERIAL PRIMARY KEY,
    experiment_name   VARCHAR(100) NOT NULL,
    user_id           VARCHAR(64) NOT NULL,
    variant           VARCHAR(50) NOT NULL,
    converted         INTEGER NOT NULL CHECK (converted IN (0, 1)),
    metric_value      DOUBLE PRECISION,
    event_ts          TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_orders_customer_date ON orders (customer_id, invoice_date);
CREATE INDEX IF NOT EXISTS idx_orders_month ON orders (invoice_month);
CREATE INDEX IF NOT EXISTS idx_order_items_invoice ON order_items (invoice_no);
CREATE INDEX IF NOT EXISTS idx_ab_exp_variant ON ab_experiments (experiment_name, variant);
