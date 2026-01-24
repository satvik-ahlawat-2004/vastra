# Payment Database Queries

## SQL Queries to Check Payments in Database

### View All Payments
```sql
USE vastra;
SELECT * FROM payments ORDER BY payment_date DESC;
```

### View Payments by Customer
```sql
SELECT * FROM payments 
WHERE customer_email = 'satvik@example.com' 
ORDER BY payment_date DESC;
```

### View Payments with Order Details
```sql
SELECT 
    p.payment_id,
    p.transaction_id,
    p.customer_email,
    p.amount,
    p.payment_method,
    p.payment_status,
    p.payment_date,
    o.order_id,
    o.product_name,
    o.status as order_status
FROM payments p
LEFT JOIN orders o ON p.payment_id = o.payment_id
ORDER BY p.payment_date DESC;
```

### Payment Statistics
```sql
-- Total revenue
SELECT SUM(amount) as total_revenue 
FROM payments 
WHERE payment_status = 'Completed';

-- Payments by status
SELECT 
    payment_status,
    COUNT(*) as count,
    SUM(amount) as total_amount
FROM payments
GROUP BY payment_status;

-- Payments by method
SELECT 
    payment_method,
    COUNT(*) as count,
    SUM(amount) as total_amount
FROM payments
WHERE payment_status = 'Completed'
GROUP BY payment_method;
```

### Recent Payments
```sql
SELECT 
    transaction_id,
    customer_email,
    amount,
    payment_method,
    payment_status,
    payment_date
FROM payments
ORDER BY payment_date DESC
LIMIT 10;
```

### Check Payment for Specific Order
```sql
SELECT 
    p.*,
    o.product_name,
    o.status as order_status
FROM payments p
JOIN orders o ON p.payment_id = o.payment_id
WHERE o.order_id = 1;  -- Replace with actual order_id
```

### Daily Payment Report
```sql
SELECT 
    DATE(payment_date) as date,
    COUNT(*) as payment_count,
    SUM(amount) as daily_revenue
FROM payments
WHERE payment_status = 'Completed'
GROUP BY DATE(payment_date)
ORDER BY date DESC;
```

### Verify Payment After Adding Product and Ordering
```sql
-- After a customer places an order, check:
SELECT 
    p.payment_id,
    p.transaction_id,
    p.amount,
    p.payment_method,
    p.payment_status,
    o.order_id,
    o.product_name,
    o.customer_email
FROM payments p
JOIN orders o ON p.payment_id = o.payment_id
WHERE o.customer_email = 'satvik@example.com'
ORDER BY p.payment_date DESC
LIMIT 5;
```
