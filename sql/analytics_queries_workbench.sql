-- ============================================
-- Analytics queries for MySQL Workbench
-- ============================================
-- In Workbench you must use LITERAL dates, not %s placeholders.
-- Edit the dates below to your desired range, then run.
-- ============================================

USE vastra;

-- Revenue & orders trend by month (fix for Error 1064: use literal dates)
-- Replace the dates with your range, e.g. last 30 days:
SELECT DATE_FORMAT(created_at, '%Y-%m') AS month,
       COALESCE(SUM(total_price), 0) AS revenue,
       COUNT(*) AS orders
FROM orders
WHERE created_at BETWEEN '2025-12-29 00:00:00' AND '2026-01-29 23:59:59'
GROUP BY DATE_FORMAT(created_at, '%Y-%m')
ORDER BY month;
