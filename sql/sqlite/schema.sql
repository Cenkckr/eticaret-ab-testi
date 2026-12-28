-- ============================================================================
-- E-Commerce Analytics, Cohort & A/B Testing Platform — SQLite 3.49 Schema
-- Local execution mirror of sql/schema.sql (PostgreSQL 16).
-- ============================================================================

DROP TABLE IF EXISTS ab_experiments;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id       INTEGER PRIMARY KEY,
    country           TEXT NOT NULL,
    first_order_date  TEXT NOT NULL
);

CREATE TABLE orders (
    invoice_no        TEXT PRIMARY KEY,
    customer_id       INTEGER NOT NULL REFERENCES customers(customer_id),
    invoice_date      TEXT NOT NULL,
    invoice_month     TEXT NOT NULL,
    country           TEXT NOT NULL,
    order_revenue     REAL NOT NULL,
    total_quantity    INTEGER NOT NULL,
    is_cancelled      INTEGER NOT NULL DEFAULT 0 CHECK (is_cancelled IN (0, 1))
);

CREATE TABLE order_items (
    item_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no        TEXT NOT NULL REFERENCES orders(invoice_no),
    stock_code        TEXT NOT NULL,
    description       TEXT,
    quantity          INTEGER NOT NULL,
    unit_price        REAL NOT NULL,
    line_revenue      REAL NOT NULL,
    invoice_date      TEXT NOT NULL,
    customer_id       INTEGER NOT NULL REFERENCES customers(customer_id)
);

CREATE TABLE ab_experiments (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment_name   TEXT NOT NULL,
    user_id           TEXT NOT NULL,
    variant           TEXT NOT NULL,
    converted         INTEGER NOT NULL CHECK (converted IN (0, 1)),
    metric_value      REAL,
    event_ts          TEXT
);

CREATE INDEX idx_orders_customer_date ON orders (customer_id, invoice_date);
CREATE INDEX idx_orders_month ON orders (invoice_month);
CREATE INDEX idx_order_items_invoice ON order_items (invoice_no);
CREATE INDEX idx_ab_exp_variant ON ab_experiments (experiment_name, variant);
