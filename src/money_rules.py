def recover_missing_totals(batch, candidate_rows, tax_rule_verified):
    batch["total_recovered"] = False
    if tax_rule_verified:
        tax = batch.loc[candidate_rows, "tax_5_percent_value"]
        batch.loc[candidate_rows, "total_value"] = tax * 21
        batch.loc[candidate_rows, "total_recovered"] = True