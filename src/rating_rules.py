

def valid_rating(values, parse_errors):
    in_range = values.between(1, 10)
    return (~parse_errors) & (values.isna() | in_range)