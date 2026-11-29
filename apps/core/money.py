from decimal import Decimal, InvalidOperation


def group(value):
    """Whole number with Vietnamese thousands dots: 1250000 -> '1.250.000'."""
    try:
        return f'{Decimal(str(value)):,.0f}'.replace(',', '.')
    except (InvalidOperation, ValueError, TypeError):
        return '0'


def vnd(value):
    """Amount in đồng as Vietnamese readers write it: 59000 -> '59.000đ'."""
    return group(value) + 'đ'
