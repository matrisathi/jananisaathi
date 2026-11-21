"""Pregnancy-dating arithmetic (registration redesign; decided 15 Nov 2026).

These are the standard dating conventions, used only to show a PROVISIONAL
estimate until a clinician confirms or corrects the dating:

- EDD = LMP + 280 days.
- Gestational age on a date = days since LMP (or 280 days before the EDD),
  shown as completed weeks + days.
- Trimester: 1st up to 13 weeks 6 days, 2nd from 14 weeks 0 days to
  27 weeks 6 days, 3rd from 28 weeks 0 days.

The rule is listed for the doctor's sign-off in docs/review (D05). Nothing
here flags, scores or interprets anything; an implausible result (before
the LMP, or beyond 44 weeks) is returned as None rather than shown.
"""

from dataclasses import dataclass
from datetime import date, timedelta

PREGNANCY_DAYS = 280
MAX_PLAUSIBLE_DAYS = 44 * 7


def edd_from_lmp(lmp: date) -> date:
    return lmp + timedelta(days=PREGNANCY_DAYS)


@dataclass(frozen=True)
class GestationalAge:
    weeks: int
    days: int
    total_days: int
    trimester: int
    basis: str  # "LMP" or "EDD"


def trimester_for(total_days: int) -> int:
    if total_days < 14 * 7:
        return 1
    if total_days < 28 * 7:
        return 2
    return 3


def gestational_age(on: date, lmp: date | None = None, edd: date | None = None) -> GestationalAge | None:
    """From the LMP if known, else from the EDD. None if neither is known or
    the result is outside 0..44 weeks (shown as 'check the dates')."""
    if lmp is not None:
        start, basis = lmp, "LMP"
    elif edd is not None:
        start, basis = edd - timedelta(days=PREGNANCY_DAYS), "EDD"
    else:
        return None
    total = (on - start).days
    if total < 0 or total > MAX_PLAUSIBLE_DAYS:
        return None
    return GestationalAge(weeks=total // 7, days=total % 7, total_days=total, trimester=trimester_for(total), basis=basis)
