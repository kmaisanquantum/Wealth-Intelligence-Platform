"""Double-entry journal engine. Decimal only; no floats, no LLM arithmetic."""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Optional
import uuid

SUPPORTED = {"PGK", "FJD", "SBD", "VUV", "WST", "TOP", "AUD", "USD"}
ZERO_DP = {"VUV"}


class JournalError(Exception): ...
class UnbalancedJournal(JournalError): ...
class ImmutableJournal(JournalError): ...
class PermissionDenied(JournalError): ...


def register_currency(code: str, zero_dp: bool = False) -> None:
    SUPPORTED.add(code.upper())
    if zero_dp:
        ZERO_DP.add(code.upper())


def money(amount, currency: str) -> Decimal:
    if currency not in SUPPORTED:
        raise JournalError(f"unsupported currency {currency}")
    if isinstance(amount, float):
        raise JournalError("floats are not allowed")
    d = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    return d.quantize(Decimal(1) if currency in ZERO_DP else Decimal("0.01"), rounding=ROUND_HALF_EVEN)


@dataclass(frozen=True)
class Line:
    account_id: str
    currency: str
    debit: Decimal = Decimal(0)
    credit: Decimal = Decimal(0)
    fx_rate: Decimal = Decimal(1)  # original currency -> base currency
    description: str = ""

    def __post_init__(self):
        if any(isinstance(x, float) for x in (self.debit, self.credit, self.fx_rate)):
            raise JournalError("floats are not allowed")
        if self.currency not in SUPPORTED:
            raise JournalError(f"unsupported currency {self.currency}")
        if self.debit < 0 or self.credit < 0:
            raise JournalError("negative amounts not allowed")
        if (self.debit > 0) == (self.credit > 0):
            raise JournalError("line must have exactly one of debit or credit")
        if self.fx_rate <= 0:
            raise JournalError("fx_rate must be positive")

    def base_debit(self, base: str) -> Decimal:
        return money(self.debit * self.fx_rate, base)

    def base_credit(self, base: str) -> Decimal:
        return money(self.credit * self.fx_rate, base)


@dataclass
class JournalEntry:
    base_currency: str
    lines: list = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    reversal_of: Optional[str] = None
    posted_by: Optional[str] = None
    _posted: bool = field(default=False, repr=False)

    def __setattr__(self, name, value):
        if self.__dict__.get("_posted"):
            raise ImmutableJournal("posted journals are immutable; use a reversing entry")
        object.__setattr__(self, name, value)

    @property
    def posted(self) -> bool:
        return self._posted

    def add_line(self, line: Line) -> None:
        if self._posted:
            raise ImmutableJournal("posted journals are immutable; use a reversing entry")
        self.lines.append(line)

    def totals(self):
        d = sum((l.base_debit(self.base_currency) for l in self.lines), Decimal(0))
        c = sum((l.base_credit(self.base_currency) for l in self.lines), Decimal(0))
        return d, c

    def validate(self) -> None:
        if len(self.lines) < 2:
            raise UnbalancedJournal("journal needs at least two lines")
        for l in self.lines:
            if l.currency == self.base_currency and l.fx_rate != 1:
                raise JournalError("base currency lines must use fx_rate 1")
        d, c = self.totals()
        if d != c:
            raise UnbalancedJournal(f"debits {d} != credits {c}")


def post(entry: JournalEntry, permissions: frozenset, actor_id: str) -> JournalEntry:
    if "journal.post" not in permissions:
        raise PermissionDenied("journal.post required")
    if entry.posted:
        raise ImmutableJournal("already posted")
    entry.validate()
    entry.posted_by = actor_id
    entry.lines = tuple(entry.lines)
    object.__setattr__(entry, "_posted", True)
    return entry


def reverse(entry: JournalEntry) -> JournalEntry:
    """Returns a new DRAFT entry mirroring the original with debits/credits swapped."""
    if not entry.posted:
        raise JournalError("only posted journals can be reversed")
    rev = JournalEntry(base_currency=entry.base_currency, reversal_of=entry.id)
    for l in entry.lines:
        rev.add_line(Line(l.account_id, l.currency, debit=l.credit, credit=l.debit,
                          fx_rate=l.fx_rate, description=f"Reversal: {l.description}"))
    return rev
