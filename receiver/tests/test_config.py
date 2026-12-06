import stat

from audiohere.config import load_or_create_token, write_token


def test_token_created_and_stable(tmp_path):
    p = tmp_path / "sub" / "token"
    t = load_or_create_token(p)
    assert len(t) == 26 and t.isalnum() and t == t.upper()
    assert stat.S_IMODE(p.stat().st_mode) == 0o600
    assert stat.S_IMODE(p.parent.stat().st_mode) == 0o700
    assert load_or_create_token(p) == t


def test_new_token_replaces(tmp_path):
    p = tmp_path / "token"
    t = load_or_create_token(p)
    assert write_token(p) != t
