from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from newspaper.config import Schedule
from newspaper.pipeline import edition_date

KOLKATA = Schedule(ready_time="07:00", timezone="Asia/Kolkata")
LOS_ANGELES = Schedule(ready_time="07:00", timezone="America/Los_Angeles")


def kolkata(hour: int, minute: int, day: int = 30) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=ZoneInfo("Asia/Kolkata"))


def test_one_minute_before_the_ready_time_is_today():
    assert edition_date(kolkata(6, 59), KOLKATA) == date(2026, 11, 30)


def test_at_the_ready_time_is_tomorrow():
    assert edition_date(kolkata(7, 0), KOLKATA) == date(2026, 12, 1)


def test_one_minute_after_the_ready_time_is_tomorrow():
    assert edition_date(kolkata(7, 1), KOLKATA) == date(2026, 12, 1)


def test_utc_now_is_converted_to_a_timezone_east_of_utc():
    # 20:00 UTC on 30 Nov is 01:30 on 1 Dec in Kolkata, before that day's 07:00.
    assert edition_date(datetime(2026, 11, 30, 20, 0, tzinfo=UTC), KOLKATA) == date(2026, 12, 1)


def test_utc_now_is_converted_to_a_timezone_west_of_utc():
    # 05:00 UTC on 1 Dec is 21:00 on 30 Nov in Los Angeles, after that day's 07:00.
    assert edition_date(datetime(2026, 12, 1, 5, 0, tzinfo=UTC), LOS_ANGELES) == date(2026, 12, 1)
    # 14:00 UTC on 1 Dec is 06:00 on 1 Dec in Los Angeles, before its 07:00.
    assert edition_date(datetime(2026, 12, 1, 14, 0, tzinfo=UTC), LOS_ANGELES) == date(2026, 12, 1)


def test_just_before_and_after_local_midnight():
    assert edition_date(kolkata(23, 59), KOLKATA) == date(2026, 12, 1)
    assert edition_date(kolkata(0, 0, day=30), KOLKATA) == date(2026, 11, 30)


def test_a_late_ready_time_near_midnight():
    schedule = Schedule(ready_time="23:59", timezone="Asia/Kolkata")
    assert edition_date(kolkata(23, 58), schedule) == date(2026, 11, 30)
    assert edition_date(kolkata(23, 59), schedule) == date(2026, 12, 1)


def test_a_naive_now_is_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        edition_date(datetime(2026, 11, 30, 6, 0), KOLKATA)
