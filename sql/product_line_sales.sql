SELECT product_line,
       SUM(total_units) AS sales_units,
       ROUND(AVG(rating), 2) AS average_rating,
       COUNT(rating) AS observed_ratings
FROM sales
GROUP BY product_line
ORDER BY sales_units DESC, product_line;