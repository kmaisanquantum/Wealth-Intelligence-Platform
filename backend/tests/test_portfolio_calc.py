from decimal import Decimal as D
import pytest
from app.domains.portfolio.calc import allocation, irr, time_weighted_return, weighted_average_cost


def test_wac():
    assert weighted_average_cost([(D(100), D(10)), (D(100), D(20))]) == D(15)


def test_allocation_sums_to_one():
    a = allocation({"eq": D(60), "bond": D(30), "cash": D(10)})
    assert a["eq"] == D("0.6") and sum(a.values()) == 1


def test_twr_two_periods():
    # +10% then -5%
    r = time_weighted_return([(D(100), D(110), D(0)), (D(110), D("104.5"), D(0))])
    assert abs(r - D("0.0450")) < D("1e-9")


def test_twr_neutralises_flows():
    r = time_weighted_return([(D(100), D(110), D(0)), (D(110), D(231), D(100))])
    assert abs(r - D("0.21")) < D("1e-9")  # 1.10 * (231/210) - 1; the 100 inflow is neutralised


def test_irr_known():
    assert abs(irr([D(-100), D(0), D(121)]) - D("0.1")) < D("1e-9")


def test_irr_needs_both_signs():
    with pytest.raises(ValueError):
        irr([D(1), D(2)])
