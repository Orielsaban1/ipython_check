def test_new_statistics_are_zero(usage_statistics):
    assert (usage_statistics.total_executions, usage_statistics.total_restarts, usage_statistics.started_at) == (
        0,
        0,
        None,
    )


def test_kernel_start_records_time_and_startup_error(usage_statistics, fixed_now):
    usage_statistics.record_kernel_started(fixed_now, "ImportError: x")
    assert (usage_statistics.started_at, usage_statistics.startup_error) == (fixed_now, "ImportError: x")


def test_restart_counts_and_clears_the_old_startup_error(usage_statistics, fixed_now):
    usage_statistics.record_kernel_started(fixed_now, "old error")
    usage_statistics.record_kernel_restarted(fixed_now)
    assert (usage_statistics.total_restarts, usage_statistics.startup_error) == (1, None)


def test_finished_executions_are_counted(usage_statistics):
    usage_statistics.record_execution_finished()
    usage_statistics.record_execution_finished()
    assert usage_statistics.total_executions == 2


def test_stop_clears_the_start_time(usage_statistics, fixed_now):
    usage_statistics.record_kernel_started(fixed_now)
    usage_statistics.record_kernel_stopped()
    assert usage_statistics.started_at is None
