"""Colombian phone numbers, as people type them: one shape for the clients' and the
businesses' phones, so a wa.me link is always one step away."""

import re

from rest_framework import serializers

PHONE = 'Escribe un número de 10 dígitos, como 300 123 4567.'
# Spaces, dashes, dots and parentheses people type in phone numbers
PHONE_DECORATION = re.compile(r'[\s().-]')
# Colombian numbers have 10 digits: mobiles start with 3, landlines with 60
COLOMBIAN_NUMBER = re.compile(r'3[0-9]{9}|60[0-9]{8}')  # \d would also take ٣٠٠ or ３００


def ten_digits(value):
    """'+57 300-123 4567' -> '3001234567'. Saved this way, a wa.me link is one step away."""
    digits = PHONE_DECORATION.sub('', value)
    if digits.startswith('+57'):
        digits = digits[3:]
    elif digits.startswith('57') and len(digits) == 12:
        digits = digits[2:]
    if not COLOMBIAN_NUMBER.fullmatch(digits):
        raise serializers.ValidationError(PHONE)
    return digits
