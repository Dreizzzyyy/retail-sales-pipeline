SELECT substr(sale_date, 1, 7) AS sale_month,
       SUM(total_units) AS sales_units
FROM sales
GROUP BY sale_month
ORDER BY sale_month;