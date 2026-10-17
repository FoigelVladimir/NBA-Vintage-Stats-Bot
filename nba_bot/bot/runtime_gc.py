"""Keep cyclic collection enabled while avoiding scans of transient request graphs."""
import gc
import logging
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def runtime_gc_policy(threshold0: int) -> Iterator[None]:
    """Tune only the nursery threshold for this runtime; restore the caller's policy.

    Reference counting is unchanged; this policy never disables collection.
    Older-generation ratios and an explicitly disabled collector are preserved.
    """
    if type(threshold0) is not int or not 700 <= threshold0 <= 1_000_000:
        raise ValueError("GC threshold must be an integer between 700 and 1000000")
    previous = gc.get_threshold()
    configured = (threshold0, previous[1], previous[2])
    gc.set_threshold(*configured)
    logging.getLogger(__name__).info("Runtime GC thresholds: %s (previous %s)", configured, previous)
    try:
        yield
    finally:
        gc.set_threshold(*previous)
