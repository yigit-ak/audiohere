from __future__ import annotations

from collections import deque

SILENCE = bytes(960)


def seq_diff(a: int, b: int) -> int:
    """Signed serial-arithmetic difference a - b for u32."""
    return ((a - b + 0x80000000) & 0xFFFFFFFF) - 0x80000000


class JitterBuffer:
    """Not thread safe on its own; callers hold a lock."""

    def __init__(self, target: int = 3, max_depth: int = 12, frame_bytes: int = 960, slots_per_2s: int = 200):
        self.target = target
        self.max_depth = max_depth
        self.silence = bytes(frame_bytes)
        self.frames: dict[int, bytes] = {}
        self.next_seq = 0
        self.primed = False
        self.lost = 0
        self.late = 0
        self._depths: deque[int] = deque(maxlen=slots_per_2s)

    def depth(self) -> int:
        return len(self.frames)

    def _oldest(self) -> int:
        base = next(iter(self.frames))
        return min(self.frames, key=lambda s: seq_diff(s, base))

    def push(self, seq: int, payload: bytes) -> None:
        if self.primed and seq_diff(seq, self.next_seq) < 0:
            self.late += 1
            return
        self.frames[seq] = payload or self.silence
        while len(self.frames) > self.max_depth:
            del self.frames[self._oldest()]
            if self.primed:
                self.next_seq = self._oldest()

    def pop(self) -> bytes:
        """Return the frame for this write slot (silence if none)."""
        if not self.primed:
            if len(self.frames) >= self.target:
                self.primed = True
                self.next_seq = self._oldest()
                self._depths.clear()
            else:
                return self.silence
        if not self.frames:
            self.primed = False  # ran dry: re-prime
            return self.silence
        self._depths.append(len(self.frames))
        if len(self._depths) == self._depths.maxlen and sum(self._depths) / len(self._depths) > self.target + 2:
            self.frames.pop(self.next_seq, None)
            self.next_seq = (self.next_seq + 1) & 0xFFFFFFFF
            self._depths.clear()
            if not self.frames:
                self.primed = False
                return self.silence
        frame = self.frames.pop(self.next_seq, None)
        self.next_seq = (self.next_seq + 1) & 0xFFFFFFFF
        if frame is None:
            self.lost += 1
            return self.silence
        return frame

    def reset(self) -> None:
        self.frames.clear()
        self.primed = False
