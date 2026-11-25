SELECT branch_code,
       COUNT(*) AS invoices,
       ROUND(100.0 * COUNT(*) FILTER (WHERE payment = 'Cash')
             / COUNT(*), 2) AS cash_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE payment IN ('Credit card', 'Ewallet'))
             / COUNT(*), 2) AS electronic_pct
FROM sales
GROUP BY branch_code
ORDER BY branch_code;
