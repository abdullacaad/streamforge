from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")

logger = logging.getLogger(__name__)


class TransientError(Exception):
    """Base exception for retryable/transient failures (e.g. broker timeouts, disconnects)."""


class NonRetryableError(Exception):
    """Base exception for permanent failures that should go straight to DLQ or fail fast."""


@dataclass(frozen=True)
class RetryPolicy:
    """Configuration for exponential backoff with jitter."""

    max_attempts: int = 3
    base_delay_seconds: float = 0.1
    max_delay_seconds: float = 5.0
    exponential_base: float = 2.0
    jitter_ratio: float = 0.2

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if self.base_delay_seconds < 0:
            raise ValueError("base_delay_seconds must be >= 0")
        if self.max_delay_seconds < self.base_delay_seconds:
            raise ValueError("max_delay_seconds must be >= base_delay_seconds")
        if self.exponential_base < 1.0:
            raise ValueError("exponential_base must be >= 1.0")
        if not (0.0 <= self.jitter_ratio <= 1.0):
            raise ValueError("jitter_ratio must be between 0.0 and 1.0")

    def compute_delay(
        self,
        attempt: int,
        rng: Callable[[float, float], float] = random.uniform,
    ) -> float:
        """Compute backoff delay for a 1-indexed failed attempt."""
        if attempt < 1:
            raise ValueError("attempt must be >= 1")
        raw = min(
            self.max_delay_seconds,
            self.base_delay_seconds * (self.exponential_base ** (attempt - 1)),
        )
        if self.jitter_ratio == 0.0 or raw == 0.0:
            return raw
        spread = raw * self.jitter_ratio
        low = max(0.0, raw - spread)
        high = min(self.max_delay_seconds, raw + spread)
        return rng(low, high)


def execute_with_retry[T](
    operation: Callable[[], T],
    policy: RetryPolicy,
    *,
    retryable_exceptions: tuple[type[BaseException], ...] = (
        TransientError,
        TimeoutError,
        ConnectionError,
    ),
    sleep_fn: Callable[[float], None] = time.sleep,
    rng_fn: Callable[[float, float], float] = random.uniform,
    operation_name: str = "operation",
    on_retry: Callable[[int, BaseException, float], None] | None = None,
) -> T:
    """Execute ``operation`` retrying only on ``retryable_exceptions``.

    ``sleep_fn`` and ``rng_fn`` are injectable so unit tests run instantaneously
    and deterministically without real sleeps.
    """
    attempt = 1
    while True:
        try:
            return operation()
        except retryable_exceptions as exc:
            if attempt >= policy.max_attempts:
                logger.error(
                    "%s failed after %d/%d attempts: %s",
                    operation_name,
                    attempt,
                    policy.max_attempts,
                    exc,
                )
                raise
            delay = policy.compute_delay(attempt, rng=rng_fn)
            logger.warning(
                "%s transient failure on attempt %d/%d (%s); retrying in %.4fs",
                operation_name,
                attempt,
                policy.max_attempts,
                exc,
                delay,
            )
            if on_retry is not None:
                on_retry(attempt, exc, delay)
            sleep_fn(delay)
            attempt += 1


async def execute_with_retry_async(
    operation,
    policy,
    *,
    retryable_exceptions=(Exception,),
    sleep_fn=None,
    operation_name="operation",
):
    """Async variant; sleep_fn is an async callable taking seconds (injectable for tests)."""
    import asyncio

    attempt = 1
    while True:
        try:
            return await operation()
        except retryable_exceptions as exc:
            if attempt >= policy.max_attempts:
                logger.error("%s failed after %d attempts: %s", operation_name, attempt, exc)
                raise
            delay = policy.compute_delay(attempt)
            logger.warning(
                "%s attempt %d failed (%s); retrying in %.3fs", operation_name, attempt, exc, delay
            )
            await (sleep_fn(delay) if sleep_fn else asyncio.sleep(delay))
            attempt += 1
