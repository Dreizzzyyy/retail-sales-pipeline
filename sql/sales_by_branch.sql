SELECT branch_code, SUM(total_units) AS sales_units
FROM sales
GROUP BY branch_code
ORDER BY sales_units DESC, branch_code;
