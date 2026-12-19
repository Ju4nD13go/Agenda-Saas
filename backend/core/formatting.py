"""How dates and times are written for people in Colombia."""


def format_time(value):
    """3:00 p. m."""
    suffix = 'a. m.' if value.hour < 12 else 'p. m.'
    return f'{value.hour % 12 or 12}:{value:%M} {suffix}'
