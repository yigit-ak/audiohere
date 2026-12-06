from __future__ import annotations

import math
import sys
from array import array
from collections.abc import Iterator


def tone_frames(freq: float = 440.0, rate: int = 48000, n: int = 480, amp: float = 0.3) -> Iterator[bytes]:
    """Yield n-sample s16le mono frames of a sine, phase continuous across frames."""
    k = 0
    w = 2.0 * math.pi * freq / rate
    peak = amp * 32767
    while True:
        a = array("h", (int(peak * math.sin(w * (k + i))) for i in range(n)))
        k += n
        if sys.byteorder == "big":
            a.byteswap()
        yield a.tobytes()
