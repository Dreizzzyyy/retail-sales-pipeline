INSERT INTO sales (
    invoice_id, sale_date, branch_code, customer_type, gender, product_line,
    payment, tax_units, total_units, rating, total_recovered, source_file, source_row
) VALUES (
    :invoice_id, :sale_date, :branch_code, :customer_type, :gender, :product_line,
    :payment, :tax_units, :total_units, :rating, :total_recovered, :source_file, :source_row
);