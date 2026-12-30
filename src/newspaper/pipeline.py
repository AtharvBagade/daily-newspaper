"""Generating one edition: which date it is for, and the run that produces it.

`edition_date` is pure, so the CLI passes it the real clock. `run` is a stub
until the fetch, group, filter, enrich, summary and editor steps exist.
"""

import logging
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from newspaper.config import Config, Schedule
from newspaper.storage import Storage

log = logging.getLogger(__name__)


def edition_date(now: datetime, schedule: Schedule) -> date:
    """The date of the next ready time strictly after `now`, in the schedule's timezone."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(ZoneInfo(schedule.timezone))
    ready = time.fromisoformat(schedule.ready_time)
    if local.time().replace(tzinfo=None) < ready:
        return local.date()
    return local.date() + timedelta(days=1)


def run(config: Config, storage: Storage, day: date) -> bool:
    """Generate the edition for `day`. Returns whether it was published.

    Tasks 6–11 fill this in; until then every run fails.
    """
    log.error("pipeline not implemented yet")
    return False
