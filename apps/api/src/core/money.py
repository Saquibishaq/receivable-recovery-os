from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MINOR_UNITS_BY_CURRENCY: dict[str, int] = {
    "INR": 2,
    "USD": 2,
    "EUR": 2,
    "GBP": 2,
    "AED": 2,
    "SGD": 2,
}


def get_minor_digits(currency: str) -> int:
    return MINOR_UNITS_BY_CURRENCY.get(currency.upper(), 2)


def decimal_to_minor(amount: str | int | Decimal, currency: str = "INR") -> int:
    """Convert an exact decimal/string/int amount to integer minor units (never float)."""
    if isinstance(amount, float):
        raise ValueError("Binary floating point is not permitted for monetary amounts.")
    try:
        dec = Decimal(str(amount).replace(",", "").strip())
    except InvalidOperation as exc:
        raise ValueError(f"Invalid monetary amount: {amount!r}") from exc
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"Invalid monetary amount: {amount!r}")
    digits = get_minor_digits(currency)
    scale = Decimal(10) ** digits
    quantized = (dec * scale).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(quantized)


def minor_to_decimal_str(amount_minor: int, currency: str = "INR") -> str:
    digits = get_minor_digits(currency)
    scale = Decimal(10) ** digits
    val = (Decimal(amount_minor) / scale).quantize(Decimal(f"1.{'0' * digits}"))
    return f"{val:.{digits}f}"


def format_inr(amount_minor: int) -> str:
    """Format integer paise as Indian grouped rupee string (e.g. ₹1,25,000.00)."""
    sign = "-" if amount_minor < 0 else ""
    abs_val = abs(amount_minor)
    rupees, paise = divmod(abs_val, 100)
    s = str(rupees)
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        s = ",".join(reversed(groups)) + "," + last3
    return f"{sign}₹{s}.{paise:02d}"
