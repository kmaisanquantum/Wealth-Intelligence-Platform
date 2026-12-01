"""Deterministic portfolio maths (Decimal)."""
from decimal import Decimal, getcontext
getcontext().prec = 40


def weighted_average_cost(lots):
    """lots = [(quantity, unit_cost)]; returns average unit cost."""
    qty = sum((q for q, _ in lots), Decimal(0))
    if qty <= 0:
        raise ValueError("total quantity must be positive")
    return sum((q * c for q, c in lots), Decimal(0)) / qty


def allocation(values):
    total = sum(values.values(), Decimal(0))
    if total <= 0:
        raise ValueError("total value must be positive")
    return {k: v / total for k, v in values.items()}


def time_weighted_return(periods):
    """periods = [(start_value, end_value, net_external_flow_at_start)]. Cumulative TWR."""
    acc = Decimal(1)
    for start, end, flow in periods:
        base = start + flow
        if base <= 0:
            raise ValueError("period base value must be positive")
        acc *= end / base
    return acc - 1


def irr(flows, tol=Decimal("1e-12")):
    """Periodic IRR by bisection. flows[0] is typically negative."""
    if not (any(f > 0 for f in flows) and any(f < 0 for f in flows)):
        raise ValueError("flows need both signs")
    npv = lambda r: sum((f / (1 + r) ** i for i, f in enumerate(flows)), Decimal(0))
    lo, hi = Decimal("-0.99"), Decimal("10")
    if npv(lo) * npv(hi) > 0:
        raise ValueError("no IRR bracketed")
    for _ in range(300):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
        if hi - lo < tol:
            break
    return (lo + hi) / 2
