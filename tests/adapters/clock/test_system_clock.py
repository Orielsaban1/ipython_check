from datetime import UTC, datetime, timedelta

from exec_server.adapters.clock.system_clock import SystemClock


def test_current_time_is_close_to_real_utc_time():
    assert abs(SystemClock().current_time() - datetime.now(UTC)) < timedelta(seconds=5)


def test_current_time_is_in_utc():
    assert SystemClock().current_time().utcoffset() == timedelta(0)
