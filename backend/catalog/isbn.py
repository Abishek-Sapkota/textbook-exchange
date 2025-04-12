import re


def normalise_isbn(value):
    return re.sub(r"[\s-]", "", value)


def is_isbn13(value):
    if not re.fullmatch(r"[0-9]{13}", value):
        return False
    # Digits are weighted 1, 3, 1, 3, ... and the total must be a multiple of 10.
    total = sum(int(digit) * (3 if index % 2 else 1) for index, digit in enumerate(value))
    return total % 10 == 0
