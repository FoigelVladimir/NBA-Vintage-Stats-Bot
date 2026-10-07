"""Unit tests for Network Resilience Circuit Breaker state machine."""
import time
import pytest
from unittest.mock import MagicMock

from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.nba_api_adapter import CircuitBreaker, CircuitState, NBAApiAdapter


def test_circuit_breaker_initial_state():
    """Verify that Circuit Breaker starts in CLOSED state with 0 failures."""
    cb = CircuitBreaker(failure_threshold=5, recovery_timeout=120.0)
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 0
    assert cb.can_execute() is True


def test_circuit_breaker_transition_to_open_after_5_failures():
    """Verify that 5 consecutive failures trip the breaker to OPEN."""
    cb = CircuitBreaker(failure_threshold=5, recovery_timeout=120.0)

    for i in range(4):
        cb.record_failure()
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == i + 1
        assert cb.can_execute() is True

    # 5th failure trips the circuit
    cb.record_failure()
    assert cb.state == CircuitState.OPEN
    assert cb.failure_count == 5
    assert cb.can_execute() is False


def test_circuit_breaker_recovery_to_half_open_and_closed(monkeypatch):
    """Verify that after recovery timeout expires, breaker transitions to HALF_OPEN and then CLOSED on success."""
    cb = CircuitBreaker(failure_threshold=5, recovery_timeout=120.0)

    # Trip the circuit
    for _ in range(5):
        cb.record_failure()
    assert cb.state == CircuitState.OPEN
    assert cb.can_execute() is False

    # Simulate passing 119 seconds (still within timeout)
    original_failure_time = cb.last_failure_time
    monkeypatch.setattr(time, "time", lambda: original_failure_time + 119.0)
    assert cb.can_execute() is False
    assert cb.state == CircuitState.OPEN

    # Simulate passing 121 seconds (timeout elapsed)
    monkeypatch.setattr(time, "time", lambda: original_failure_time + 121.0)
    assert cb.can_execute() is True
    assert cb.state == CircuitState.HALF_OPEN

    # Probe request succeeds -> returns to CLOSED
    cb.record_success()
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 0
    assert cb.can_execute() is True


def test_circuit_breaker_half_open_failure_reopens(monkeypatch):
    """Verify that failure during HALF_OPEN immediately trips back to OPEN."""
    cb = CircuitBreaker(failure_threshold=5, recovery_timeout=120.0)

    for _ in range(5):
        cb.record_failure()

    original_failure_time = cb.last_failure_time
    monkeypatch.setattr(time, "time", lambda: original_failure_time + 121.0)
    assert cb.can_execute() is True
    assert cb.state == CircuitState.HALF_OPEN

    # Probe request fails
    cb.record_failure()
    assert cb.state == CircuitState.OPEN
    assert cb.can_execute() is False


def test_circuit_breaker_manual_reset():
    """Verify that reset() restores initial CLOSED state."""
    cb = CircuitBreaker(failure_threshold=5, recovery_timeout=120.0)
    for _ in range(5):
        cb.record_failure()
    assert cb.state == CircuitState.OPEN

    cb.reset()
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 0
    assert cb.can_execute() is True


@pytest.mark.asyncio
async def test_execute_with_resilience_fast_fail_when_circuit_open():
    """Verify that adapter fast-fails immediately when circuit breaker is OPEN."""
    adapter = NBAApiAdapter()
    adapter.circuit_breaker.state = CircuitState.OPEN
    adapter.circuit_breaker.last_failure_time = time.time()

    mock_func = MagicMock()
    with pytest.raises(StatsServiceUnavailableError):
        await adapter._execute_with_resilience(mock_func)

    # Underlying function was not even called, protecting threads
    mock_func.assert_not_called()


@pytest.mark.asyncio
async def test_execute_with_resilience_does_not_retry_non_transient_parse_error():
    """A malformed endpoint response fails over immediately instead of repeating three times."""
    adapter = NBAApiAdapter()
    adapter.transport._min_request_interval = 0
    attempts = 0

    def malformed_response():
        nonlocal attempts
        attempts += 1
        raise AttributeError("'NoneType' object has no attribute 'get'")

    with pytest.raises(StatsServiceUnavailableError, match="ответ, который не удалось обработать"):
        await adapter._execute_with_resilience(malformed_response)

    assert attempts == 1
