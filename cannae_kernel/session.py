"""Session and business date vocabulary, stated by an authority.

National Securities Clearing Corporation (NSCC) Rule 1, quoted in Securities
and Exchange Commission (SEC) Release 34-105565, page 8:

    "any pre-market trading sessions, core trading sessions, post-market trading
    sessions or overnight trading sessions."

Primary text is pinned in Project-Atreides at
atreides/customer_protection/rules/sources/sec-34-105565.txt with SHA-256
7f2153672fb98afc40287d374d6e72bb4f69026e713a0836d99fceba3b976da0.

REGULAR represents the existing core-session vocabulary. CLOSING_PERIOD remains
unchanged. PRE_MARKET and POST_MARKET are additive names. Hours, dates, bands,
holidays and venue-specific session policy belong to the domain authorities.
This module never derives a session or business date from a timestamp.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from cannae_kernel._model import KernelModel, NonEmptyStr

__all__ = [
    "BusinessDate",
    "BusinessDateNotEstablishedError",
    "MarketSession",
    "SessionContext",
]


class MarketSession(StrEnum):
    """Which session an operation belongs to. The risk regime differs by session."""

    REGULAR = "REGULAR"
    """The regular session."""

    CLOSING_PERIOD = "CLOSING_PERIOD"
    """The closing period, which carries wider Limit Up-Limit Down bands than REGULAR."""

    OVERNIGHT = "OVERNIGHT"
    """The overnight session, with hours and risk rules fixed by its venue."""

    PRE_MARKET = "PRE_MARKET"
    """The pre-market session."""

    POST_MARKET = "POST_MARKET"
    """The post-market session."""


class BusinessDateNotEstablishedError(LookupError):
    """Raised when a business date is required and none has been established.

    The kernel's name for what Atreides reports as
    ``PROCESSING_DATE_NOT_ESTABLISHED``: not an error in the data, but a refusal
    to invent a date that no authority has fixed.
    """


class BusinessDate(KernelModel):
    """A business date that some authority fixed, on a named calendar.

    There is no constructor from a datetime, and that is the point. A wall-clock
    instant does not establish a business date: 10pm Eastern on a Sunday belongs
    to Monday's trading day, and the same instant on a Reserve Bank holiday
    belongs to no Fedwire Funds business date at all.
    """

    value: date
    calendar: NonEmptyStr
    """Which calendar fixed it: a settlement rail's or a market's, not "the" calendar.

    Two calendars disagree about the same instant all the time, so a date with no
    calendar beside it is not yet an answer.
    """
    established_by: NonEmptyStr
    """What fixed it: the session-closure message, the rail's published calendar,
    or the operator who entered it. Never "derived from the timestamp"."""


class SessionContext(KernelModel):
    """What a gate must be told rather than work out.

    Carried on ``ApprovedIntentEnvelope`` and ``SettlementObligationEnvelope``, so
    that neither the session nor the settlement business date is reconstructed
    downstream from a timestamp.
    """

    session: MarketSession
    business_date: BusinessDate
