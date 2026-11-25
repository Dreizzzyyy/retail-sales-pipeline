WITH ranked AS (
    SELECT branch_code, product_line, SUM(total_units) AS sales_units,
           ROW_NUMBER() OVER (
               PARTITION BY branch_code
               ORDER BY SUM(total_units) DESC, product_line ASC
           ) AS position
    FROM sales
    GROUP BY branch_code, product_line
)
SELECT branch_code, product_line, sales_units
FROM ranked
WHERE position = 1
ORDER BY branch_code;
