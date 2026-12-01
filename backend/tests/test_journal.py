from decimal import Decimal as D
import pytest
from app.domains.financial.journal import (ImmutableJournal, JournalEntry, JournalError, Line,
                                           PermissionDenied, UnbalancedJournal, money, post, reverse)

PERMS = frozenset({"journal.post"})


def entry(amount="100.00"):
    e = JournalEntry("PGK")
    e.add_line(Line("cash", "PGK", debit=D(amount)))
    e.add_line(Line("income", "PGK", credit=D(amount)))
    return e


def test_balanced_journal_posts():
    e = post(entry(), PERMS, "u1")
    assert e.posted and e.posted_by == "u1"


def test_unbalanced_rejected():
    e = JournalEntry("PGK")
    e.add_line(Line("a", "PGK", debit=D("100")))
    e.add_line(Line("b", "PGK", credit=D("99.99")))
    with pytest.raises(UnbalancedJournal):
        post(e, PERMS, "u1")


def test_single_line_rejected():
    e = JournalEntry("PGK")
    e.add_line(Line("a", "PGK", debit=D("1")))
    with pytest.raises(UnbalancedJournal):
        e.validate()


def test_unauthorised_cannot_post():
    with pytest.raises(PermissionDenied):
        post(entry(), frozenset({"journal.read"}), "u1")


def test_posted_is_immutable():
    e = post(entry(), PERMS, "u1")
    with pytest.raises(ImmutableJournal):
        e.add_line(Line("x", "PGK", debit=D("1")))
    with pytest.raises(ImmutableJournal):
        e.base_currency = "USD"
    with pytest.raises(ImmutableJournal):
        e.lines = []
    with pytest.raises(TypeError):
        e.lines[0] = None  # lines are a tuple once posted


def test_reversal_creates_new_balanced_entry():
    orig = post(entry(), PERMS, "u1")
    rev = reverse(orig)
    assert rev.reversal_of == orig.id and rev.id != orig.id and not rev.posted
    assert rev.lines[0].credit == D("100.00") and rev.lines[1].debit == D("100.00")
    post(rev, PERMS, "u2")


def test_cannot_reverse_draft():
    with pytest.raises(JournalError):
        reverse(entry())


def test_multi_currency_uses_rate_and_balances_in_base():
    e = JournalEntry("PGK")
    e.add_line(Line("bank_usd", "USD", debit=D("100"), fx_rate=D("3.90")))
    e.add_line(Line("income", "PGK", credit=D("390.00")))
    post(e, PERMS, "u1")


def test_base_currency_line_rate_must_be_one():
    e = JournalEntry("PGK")
    e.add_line(Line("a", "PGK", debit=D("10"), fx_rate=D("2")))
    e.add_line(Line("b", "PGK", credit=D("20")))
    with pytest.raises(JournalError):
        e.validate()


def test_floats_and_bad_lines_rejected():
    with pytest.raises(JournalError):
        Line("a", "PGK", debit=100.0)
    with pytest.raises(JournalError):
        Line("a", "PGK", debit=D("1"), credit=D("1"))
    with pytest.raises(JournalError):
        Line("a", "XXX", debit=D("1"))


def test_vuv_zero_decimals_and_bankers_rounding():
    assert money(D("1234.5"), "VUV") == D("1234")
    assert money(D("0.125"), "PGK") == D("0.12")
    assert money(D("0.135"), "PGK") == D("0.14")
