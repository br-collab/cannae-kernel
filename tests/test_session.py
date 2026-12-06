"""Session and business date remain stated, never inferred from a timestamp.

The vocabulary follows the pinned NSCC definition cited in the session module.
The datetime prohibition protects the authority boundary; the Sunday fixture
assertion checks the instant used to illustrate that boundary.
"""

from __future__ import annotations

import inspect
from datetime import UTC, date, datetime
from typing import get_type_hints
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from cannae_kernel import session as session_module
from cannae_kernel.session import (
    BusinessDate,
    BusinessDateNotEstablishedError,
    MarketSession,
    SessionContext,
)

SUNDAY_2200_ET = datetime(2026, 12, 7, 3, 0, tzinfo=UTC)
"""10:00pm Eastern on Sunday 6 December 2026, which is Monday's trading day."""


def test_sunday_fixture_is_sunday_at_2200_eastern() -> None:
    eastern = SUNDAY_2200_ET.astimezone(ZoneInfo("America/New_York"))
    assert (eastern.date(), eastern.weekday(), eastern.hour, eastern.minute) == (
        date(2026, 12, 6),
        6,
        22,
        0,
    ), "SUNDAY_2200_ET must be Sunday 6 December at 22:00 America/New_York"


def _business_date() -> BusinessDate:
    return BusinessDate(
        value=date(2026, 12, 7),
        calendar="Fedwire Funds",
        established_by="the rail's published calendar",
    )


# --- the invariant ---------------------------------------------------------------


def test_no_one_can_derive_a_business_date_from_a_timestamp() -> None:
    """The helper must not exist. If it exists, everyone calls it.

    Atreides reports deriving a settlement offset from a timestamp as
    PROCESSING_DATE_NOT_ESTABLISHED. This is that refusal made structural: there
    is nothing in this module that takes a datetime.
    """
    for name, member in inspect.getmembers(session_module):
        if name.startswith("_") or not callable(member):
            continue
        if getattr(member, "__module__", None) != session_module.__name__:
            continue
        try:
            signature = inspect.signature(member)
        except ValueError:
            continue  # a builtin or exception type has no introspectable signature
        annotations = get_type_hints(member)
        for parameter in signature.parameters.values():
            assert annotations.get(parameter.name, parameter.annotation) is not datetime, (
                f"{name} takes a datetime, so a business date can be derived from one"
            )

    for forbidden in ("from_datetime", "from_timestamp", "of_instant", "for_datetime"):
        assert not hasattr(BusinessDate, forbidden), (
            f"BusinessDate.{forbidden} exists; a wall-clock instant does not "
            f"establish a business date"
        )


def test_a_business_date_must_say_who_established_it() -> None:
    """A date with no authority behind it is a guess with a type annotation."""
    with pytest.raises(ValidationError):
        BusinessDate(value=date(2026, 12, 7), calendar="Fedwire Funds")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        BusinessDate(value=date(2026, 12, 7), calendar="Fedwire Funds", established_by="")


def test_a_business_date_must_say_which_calendar_fixed_it() -> None:
    """Two calendars disagree about the same instant, so the date alone is not an answer."""
    with pytest.raises(ValidationError):
        BusinessDate(value=date(2026, 12, 7), established_by="the rail")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        BusinessDate(value=date(2026, 12, 7), calendar="", established_by="the rail")


def test_the_same_instant_is_a_different_business_date_on_a_different_calendar() -> None:
    """Why `calendar` is required rather than assumed: this is the ordinary case."""
    fedwire = BusinessDate(
        value=date(2026, 12, 7),
        calendar="Fedwire Funds",
        established_by="the rail's published calendar",
    )
    market = BusinessDate(
        value=date(2026, 12, 6),
        calendar="NMS trading day",
        established_by="the session-closure message",
    )
    assert fedwire != market, "two calendars' answers are being treated as one"


# --- the session -----------------------------------------------------------------


def test_market_session_vocabulary_is_additive() -> None:
    """NSCC Rule 1 names pre-market, core, post-market and overnight sessions.

    Pinned SEC 34-105565, page 8, SHA-256:
    7f2153672fb98afc40287d374d6e72bb4f69026e713a0836d99fceba3b976da0.
    """
    assert {s.value for s in MarketSession} == {
        "REGULAR",
        "CLOSING_PERIOD",
        "OVERNIGHT",
        "PRE_MARKET",
        "POST_MARKET",
    }, "SESSION_VOCABULARY must retain existing members and add pre/post market"
    for member in MarketSession:
        context = SessionContext(session=member, business_date=_business_date())
        assert SessionContext.model_validate_json(context.model_dump_json()) == context


def test_a_gate_is_told_the_session_rather_than_working_it_out() -> None:
    """A gate that does not know its session asserts a risk posture it has not checked."""
    context = SessionContext(session=MarketSession.OVERNIGHT, business_date=_business_date())
    assert context.session is MarketSession.OVERNIGHT

    with pytest.raises(ValidationError):
        SessionContext(business_date=_business_date())  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        SessionContext(session=MarketSession.OVERNIGHT)  # type: ignore[call-arg]


def test_the_session_cannot_be_inferred_from_the_context_it_is_given() -> None:
    """The 23/5 case, concretely: the same instant, two sessions, and the type
    refuses to choose. Sunday 10pm Eastern is Monday's trading day; nothing in
    the kernel turns that instant into either a session or a date."""
    for session in (MarketSession.OVERNIGHT, MarketSession.REGULAR):
        context = SessionContext(session=session, business_date=_business_date())
        assert context.session is session
    assert not hasattr(SessionContext, "for_instant")
    assert SUNDAY_2200_ET.tzinfo is UTC  # the instant exists; it decides nothing


# --- the refusal -----------------------------------------------------------------


def test_the_refusal_has_a_name_a_domain_can_raise() -> None:
    """Atreides' PROCESSING_DATE_NOT_ESTABLISHED, available to every domain."""
    assert issubclass(BusinessDateNotEstablishedError, LookupError)
    with pytest.raises(BusinessDateNotEstablishedError):
        raise BusinessDateNotEstablishedError(
            "market XNYS fixes its processing date by a session-closure message "
            "and has reported none"
        )
