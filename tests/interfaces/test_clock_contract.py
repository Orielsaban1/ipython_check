def test_current_time_is_timezone_aware(any_clock):
    assert any_clock.current_time().tzinfo is not None


def test_monotonic_seconds_never_go_backwards(any_clock):
    first_reading = any_clock.monotonic_seconds()
    assert any_clock.monotonic_seconds() >= first_reading
