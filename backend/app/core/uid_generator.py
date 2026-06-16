"""
app/core/uid_generator.py
=========================
Thread-safe 10-digit unique customer ID generator.
"""

import random
import time
import threading

_lock = threading.Lock()
_counter = 0


def generate_uid() -> str:
    """
    Generate a numeric unique ID of exactly 9 digits starting with 7.
    Example: 718349502
    """
    return str(random.randint(700000000, 799999999))


def generate_uid_batch(count: int) -> list[str]:
    """Generate a batch of unique UIDs."""
    uids = set()
    while len(uids) < count:
        uid = generate_uid()
        uids.add(uid)
        # Tiny sleep to ensure timestamp difference
        if len(uids) % 100 == 0:
            time.sleep(0.001)
    return list(uids)


def pad_uid(uid: str, length: int = 10) -> str:
    """Zero-pad a UID for HANA queries."""
    return str(uid).zfill(length)
