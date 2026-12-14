CREATE ROLE demo_reader LOGIN PASSWORD 'demo_reader';
ALTER ROLE demo_reader SET default_transaction_read_only = on;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE TEMPORARY ON DATABASE demo FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO demo_reader;

CREATE TABLE demo_customers (
    customer_id integer PRIMARY KEY,
    city text NOT NULL,
    segment text NOT NULL
);

INSERT INTO demo_customers VALUES
    (1, '杭州', 'retail'), (2, '上海', 'business'),
    (3, '杭州', 'business'), (4, '北京', 'retail');

CREATE TABLE demo_orders (
    order_id integer PRIMARY KEY,
    customer_id integer REFERENCES demo_customers,
    order_date date NOT NULL,
    status text NOT NULL,
    amount numeric(10, 2) NOT NULL
);

COMMENT ON TABLE demo_orders IS 'Synthetic order data for the local demo';
COMMENT ON COLUMN demo_orders.amount IS 'Order amount in CNY';

INSERT INTO demo_orders (order_id, customer_id, order_date, status, amount) VALUES
    (1, 1, '2026-01-01', 'paid', 120.00),
    (2, 2, '2026-01-01', 'cancelled', 40.00),
    (3, 1, '2026-01-02', 'paid', 75.50),
    (4, 3, '2026-01-03', 'pending', 99.00),
    (5, 2, '2026-01-04', 'paid', 210.00),
    (6, 3, '2026-01-05', 'cancelled', 60.50);

GRANT SELECT ON demo_orders, demo_customers TO demo_reader;
