from apps.system.infrastructure import should_skip_claimed_job


def test_queue_duplicate_claims_skip_completed_and_dead_letter_jobs() -> None:
    assert should_skip_claimed_job("completed") is True
    assert should_skip_claimed_job("dead_letter") is True
    assert should_skip_claimed_job("queued") is False
    assert should_skip_claimed_job("failed") is False
    assert should_skip_claimed_job("running") is False
