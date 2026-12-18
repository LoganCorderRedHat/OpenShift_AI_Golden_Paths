"""Kubernetes resource quantities (the subset the policy checks need)."""

from __future__ import annotations

import re
from decimal import Decimal

_SUFFIX = {
    "": Decimal(1),
    "m": Decimal("0.001"),
    "k": Decimal(10) ** 3,
    "M": Decimal(10) ** 6,
    "G": Decimal(10) ** 9,
    "T": Decimal(10) ** 12,
    "P": Decimal(10) ** 15,
    "E": Decimal(10) ** 18,
    "Ki": Decimal(2) ** 10,
    "Mi": Decimal(2) ** 20,
    "Gi": Decimal(2) ** 30,
    "Ti": Decimal(2) ** 40,
    "Pi": Decimal(2) ** 50,
    "Ei": Decimal(2) ** 60,
}
_RE = re.compile(r"^([+-]?[0-9]+(?:\.[0-9]+)?)(?:[eE]([+-]?[0-9]+))?(Ki|Mi|Gi|Ti|Pi|Ei|m|k|M|G|T|P|E)?$")


def parse(value: object) -> Decimal:
    """Parse '500m', '2', '1.5Gi', 4 -> Decimal in base units. Raises ValueError."""
    if isinstance(value, bool):
        raise ValueError(f"not a quantity: {value!r}")
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    m = _RE.match(str(value).strip())
    if not m:
        raise ValueError(f"not a quantity: {value!r}")
    number, exponent, suffix = m.groups()
    result = Decimal(number) * _SUFFIX[suffix or ""]
    if exponent:
        result *= Decimal(10) ** int(exponent)
    return result


def fmt_cpu(v: Decimal) -> str:
    return f"{v.normalize():f}" if v >= 1 else f"{int(v * 1000)}m"


def fmt_bytes(v: Decimal) -> str:
    for suffix in ("Gi", "Mi", "Ki"):
        unit = _SUFFIX[suffix]
        if v >= unit:
            return f"{(v / unit).quantize(Decimal('0.01')).normalize():f}{suffix}"
    return f"{v}"
