"""Number and money formatting shared by the PDF report and its charts."""


def _group_indian(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join([*parts, tail])


def format_money(value: float, symbol: str = "₹", code: str = "INR") -> str:
    """'₹1,23,456.50' for INR (lakh grouping), '$1,234,567.50' otherwise."""
    negative = value < 0
    whole, _, cents = f"{abs(value):.2f}".partition(".")
    grouped = _group_indian(whole) if code.upper() == "INR" else f"{int(whole):,}"
    return f"{'-' if negative else ''}{symbol}{grouped}.{cents}"


def format_compact(value: float, symbol: str = "₹") -> str:
    """Short axis labels: 950 -> '₹950', 12_500 -> '₹12.5K', 2_400_000 -> '₹2.4M'."""
    magnitude = abs(value)
    for limit, suffix in ((1_000_000, "M"), (1_000, "K")):
        if magnitude >= limit:
            text = f"{value / limit:.1f}".rstrip("0").rstrip(".")
            return f"{symbol}{text}{suffix}"
    return f"{symbol}{value:.0f}"


def format_percent(share: float) -> str:
    return f"{share * 100:.1f}%"
