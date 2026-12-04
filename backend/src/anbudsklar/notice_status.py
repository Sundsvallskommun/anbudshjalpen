"""How the deadline affects a notice, shared by ingestion, manual entry and public reads."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Final, Literal

if TYPE_CHECKING:
    from anbudsklar.models import Notice

NoticeStatus = Literal["open", "closed", "awarded", "planned"]
OPEN: Final = "open"
CLOSED: Final = "closed"


def status_from_deadline(deadline: datetime | None, now: datetime) -> Literal["open", "closed"]:
    """An open contract notice accepts applications up to its deadline, or continuously without one."""

    return CLOSED if deadline is not None and deadline <= now else OPEN


def effective_status(notice: Notice, now: datetime) -> str:
    """Even between imports and closing jobs, a reader needs the status at the time of the request."""

    if notice.status == OPEN:
        return status_from_deadline(notice.deadline_at, now)
    return notice.status
