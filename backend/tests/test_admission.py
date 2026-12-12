"""Rate limits must reject excess work and release failed delivery slots."""

import pytest
from fastapi import HTTPException

from shippulse.admission import Admission


def test_inflight_limit_and_retry_after_failure() -> None:
    admission = Admission()
    for index in range(4):
        assert admission.enter(f"sender-{index}", f"message-{index}")
    with pytest.raises(HTTPException) as error:
        admission.enter("other-sender", "extra")
    assert error.value.status_code == 429
    assert error.value.headers["Retry-After"] == "60"
    admission.leave("message-0", success=False)
    assert admission.enter("sender-0", "message-0")


def test_per_sender_limit_survives_completed_requests() -> None:
    admission = Admission()
    for index in range(10):
        key = f"message-{index}"
        assert admission.enter("one-sender", key)
        admission.leave(key, success=True)
    with pytest.raises(HTTPException) as error:
        admission.enter("one-sender", "eleventh")
    assert error.value.status_code == 429
    assert admission.enter("another-sender", "different")


def test_global_limit_across_senders() -> None:
    admission = Admission()
    for index in range(60):
        key = f"message-{index}"
        assert admission.enter(f"sender-{index}", key)
        admission.leave(key, success=True)
    with pytest.raises(HTTPException) as error:
        admission.enter("another-sender", "sixty-first")
    assert error.value.status_code == 429
