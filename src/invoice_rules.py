def find_invoice_conflicts(sales):
    repeated = sales["invoice_id"].duplicated(keep=False)
    conflicts = repeated & sales["invoice_id_valid"]
    return repeated, conflicts