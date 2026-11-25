CREATE TABLE IF NOT EXISTS branches (
    branch_code TEXT NOT NULL PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS sales (
    invoice_id TEXT NOT NULL PRIMARY KEY,
    sale_date TEXT NOT NULL,
    branch_code TEXT NOT NULL REFERENCES branches(branch_code),
    customer_type TEXT NOT NULL,
    gender TEXT NOT NULL,
    product_line TEXT NOT NULL,
    payment TEXT NOT NULL,
    tax_units INTEGER NOT NULL CHECK (tax_units > 0),
    total_units INTEGER NOT NULL CHECK (total_units = 21 * tax_units),
    rating REAL CHECK (rating BETWEEN 1 AND 10),
    total_recovered INTEGER NOT NULL CHECK (total_recovered IN (0, 1)),
    source_file TEXT NOT NULL,
    source_row INTEGER NOT NULL CHECK (source_row >= 2)
) STRICT;

INSERT INTO  branches (branch_code) 
VALUES ('A'), ('B'), ('C')
ON CONFLICT (branch_code) DO NOTHING;
