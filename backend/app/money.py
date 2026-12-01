from decimal import Decimal, InvalidOperation, localcontext

MAX_QUOTE_KZT = Decimal("10000000.00")
KZT_MINOR_UNIT = Decimal("0.01")


def validate_quote_price(value: object) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError("Invalid quote price")
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or not KZT_MINOR_UNIT <= amount <= MAX_QUOTE_KZT:
            raise ValueError("Quote price outside allowed range")
        with localcontext() as ctx:
            ctx.prec = 32
            quantized = amount.quantize(KZT_MINOR_UNIT)
        if amount != quantized:
            raise ValueError("Quote price has fractional minor units")
        return quantized
    except (InvalidOperation, TypeError, OverflowError) as exc:
        raise ValueError("Invalid quote price") from exc
