from audiohere.jitter import JitterBuffer, seq_diff

A, B = bytes([1]) * 960, bytes([2]) * 960


def f(n):
    return bytes([n]) * 960


def primed(start=0):
    jb = JitterBuffer()
    for i in range(3):
        jb.push((start + i) & 0xFFFFFFFF, f(i + 1))
    return jb


def test_in_order_after_prime():
    jb = JitterBuffer()
    jb.push(0, f(1)); jb.push(1, f(2))
    assert jb.pop() == bytes(960)  # not primed yet
    jb.push(2, f(3))
    assert [jb.pop() for _ in range(3)] == [f(1), f(2), f(3)]


def test_reorder():
    jb = JitterBuffer()
    jb.push(1, f(2)); jb.push(0, f(1)); jb.push(2, f(3))
    assert [jb.pop() for _ in range(3)] == [f(1), f(2), f(3)]


def test_loss_gives_silence():
    jb = JitterBuffer()
    jb.push(0, f(1)); jb.push(1, f(2)); jb.push(3, f(4))
    out = [jb.pop() for _ in range(4)]
    assert out[2] == bytes(960) and out[3] == f(4) and jb.lost == 1


def test_late_dropped():
    jb = primed()
    jb.pop(); jb.pop()
    jb.push(0, f(9))
    assert jb.late == 1 and f(9) not in [jb.pop(), jb.pop()]


def test_overflow_drops_oldest():
    jb = JitterBuffer()
    for i in range(20):
        jb.push(i, f(i + 1))
    assert jb.depth() == 12
    assert jb.pop() == f(9)


def test_wrap():
    jb = primed(0xFFFFFFFE)
    assert [jb.pop() for _ in range(3)] == [f(1), f(2), f(3)]
    assert seq_diff(1, 0xFFFFFFFF) == 2


def test_drift_drops_one():
    jb = JitterBuffer(slots_per_2s=20)
    seq = 0
    for _ in range(8):
        jb.push(seq, f(1)); seq += 1
    for _ in range(40):  # steady depth of 8 > target + 2
        jb.push(seq, f(1)); seq += 1
        jb.pop()
    assert jb.depth() < 8


def test_reprime_when_empty():
    jb = primed()
    for _ in range(3):
        jb.pop()
    assert jb.pop() == bytes(960) and not jb.primed
