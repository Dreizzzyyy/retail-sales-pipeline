SELECT invoice_id, sale_date, branch_code, product_line, rating
FROM sales
WHERE rating IS NOT NULL AND rating < 5
ORDER BY rating, invoice_id;