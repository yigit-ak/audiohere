from array import array
from itertools import islice

from audiohere.tone import tone_frames


def test_length_and_amplitude():
    for f in islice(tone_frames(), 5):
        assert len(f) == 960
        a = array("h", f)
        assert max(abs(x) for x in a) <= 0.3 * 32767 + 1


def test_phase_continuity():
    a = array("h")
    for f in islice(tone_frames(), 3):
        a.frombytes(f)
    # largest sample step for a 440 Hz sine at 0.3 amp is well below a jump
    step = 2 * 3.14159 * 440 / 48000 * 0.3 * 32767
    assert max(abs(a[i + 1] - a[i]) for i in range(len(a) - 1)) <= step + 2
