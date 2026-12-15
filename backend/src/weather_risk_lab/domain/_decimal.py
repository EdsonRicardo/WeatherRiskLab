from decimal import (
    MAX_EMAX,
    MAX_PREC,
    MIN_EMIN,
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DecimalException,
    DivisionByZero,
    Inexact,
    InvalidOperation,
    Overflow,
    Underflow,
)


def without_trailing_zeros(amount: Decimal) -> Decimal:
    sign, digits, exponent = amount.as_tuple()
    end = len(digits)
    while end > 1 and not digits[end - 1]:
        end -= 1
    if end == len(digits):
        return amount
    return Decimal((sign, digits[:end], exponent + len(digits) - end))


def _context(precision: int, *, exact: bool = False) -> Context:
    traps = [InvalidOperation, DivisionByZero, Overflow, Underflow]
    if exact:
        traps.append(Inexact)
    return Context(
        prec=min(precision, MAX_PREC),
        rounding=ROUND_HALF_EVEN,
        Emin=MIN_EMIN,
        Emax=MAX_EMAX,
        capitals=1,
        clamp=0,
        flags=[],
        traps=traps,
    )


def add_amounts(left: Decimal, right: Decimal) -> Decimal:
    if not left or not right:
        return left or right

    left = without_trailing_zeros(left)
    right = without_trailing_zeros(right)
    exponent = min(left.as_tuple().exponent, right.as_tuple().exponent)
    precision = max(left.adjusted(), right.adjusted(), MIN_EMIN) - exponent + 2
    try:
        return _context(precision, exact=True).add(left, right)
    except (DecimalException, MemoryError) as error:
        raise ValueError(
            "Exact monetary total exceeds supported Decimal precision or range."
        ) from error


def statistical_ratio(numerator: Decimal, denominator: Decimal) -> Decimal:
    try:
        return _context(34).divide(numerator, denominator)
    except DecimalException as error:
        raise ValueError(
            "Historical metric exceeds supported Decimal range."
        ) from error


def burn_rate(total_paid: Decimal, limit: Decimal, years: int) -> Decimal:
    if not total_paid:
        return Decimal(0)

    limit = without_trailing_zeros(limit)
    year_digits = len(str(years))
    sign, digits, exponent = limit.as_tuple()
    context = _context(len(digits) + year_digits, exact=True)

    # Scale both operands equally when the unscaled denominator might overflow.
    shift = min(0, MAX_EMAX - limit.adjusted() - year_digits)
    try:
        if shift:
            total_sign, total_digits, total_exponent = total_paid.as_tuple()
            total_paid = _context(len(total_digits), exact=True).create_decimal(
                (total_sign, total_digits, total_exponent + shift)
            )
            limit = context.create_decimal((sign, digits, exponent + shift))
        denominator = context.multiply(limit, Decimal(years))
    except (DecimalException, MemoryError) as error:
        raise ValueError(
            "Burn rate exceeds supported Decimal precision or range."
        ) from error
    return statistical_ratio(total_paid, denominator)
