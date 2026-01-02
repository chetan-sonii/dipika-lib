def validate_positive_int(value, field_name):
    if not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a positive integer")


def validate_required_fields(data, fields):
    missing = [f for f in fields if not data.get(f)]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")
