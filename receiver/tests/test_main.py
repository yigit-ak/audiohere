import sys

import pytest

from audiohere import __main__ as cli
from audiohere import pairing, server
from audiohere.config import default_token_path, load_or_create_token


class _NoSource:
    def __init__(self, backend):
        pass

    def open(self):
        pass

    def close(self):
        pass


class _NoReceiver:
    def __init__(self, cfg, token, src):
        pass

    async def run(self):
        pass


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "some-config-dir"))
    monkeypatch.setattr(cli, "PwSource", _NoSource)
    monkeypatch.setattr(cli, "_lan_ips", lambda: [])
    monkeypatch.setattr(server, "Receiver", _NoReceiver)
    monkeypatch.setattr(pairing, "start_mdns", lambda cfg: None)
    monkeypatch.setattr(pairing, "primary_ipv4", lambda: "192.0.2.7")
    monkeypatch.setattr(cli.signal, "signal", lambda *a: None)


def _run(argv, tty, monkeypatch, capsys):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: tty)
    code = cli.main(argv)
    out = capsys.readouterr()
    return code, out.out + out.err


@pytest.mark.parametrize("argv", [["serve"], ["serve", "--no-qr"], ["pair"], ["--new-token"]])
def test_token_not_written_to_non_terminal(argv, monkeypatch, capsys):
    load_or_create_token(default_token_path())
    _, output = _run(argv, False, monkeypatch, capsys)
    assert default_token_path().read_text().strip() not in output
    assert "audiohere://" not in output
    assert "audiohere pair" in output


@pytest.mark.parametrize("argv", [["serve"], ["serve", "--no-qr"], ["pair"], ["--new-token"]])
def test_token_shown_in_terminal(argv, monkeypatch, capsys):
    code, output = _run(argv, True, monkeypatch, capsys)
    assert code == 0
    assert default_token_path().read_text().strip() in output
