SELECT customer_type,
       COUNT(*) AS invoice_count,
       ROUND(AVG(total_units) / 10000.0, 2) AS avg_invoice_value
FROM sales
GROUP BY customer_type
ORDER BY avg_invoice_value DESC, customer_type;
